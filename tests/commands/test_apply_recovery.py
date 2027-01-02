"""A failed `kiln apply` puts back what it wrote, and nothing else."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils
from rn_forge.commons.runtime.console import OutputMode, console

from tests.conftest import git

from rn_forge.kiln.commands import output
from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.constants import (
    BACKUPS,
    CONFIG_PATH,
    RENDERED,
    STATE_PATH,
    ArchetypeName,
)
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.docs import generate
from rn_forge.kiln.migrations import runner

EPICS = "docs/specs/epics"
MOVES = {
    f"{EPICS}/E1-E10/E2-x": f"{EPICS}/E2-x",
    "docs/releases/R1-R10/release-3": "docs/releases/release-3",
}
TABLE = "|  |  |\n| -- | -- |\n"
EPIC = "# E2 — Epic\n\n" + TABLE + "| **State** | New |\n"
FEATURE = (
    "# F2.1 — A\n\n" + TABLE + "| **State** | New |\n| **Parent** | E2 |\n"
    "| **Iteration** | [Release 3](../../../releases/release-3/index.md) |\n"
    "| **Predecessors** | none |\n"
)
STORY = "\n## S2.1.1 — One\n\n**State:** New\n"
RELEASE = (
    "# Release 3\n\n" + TABLE + "| **Status** | planned |\n\n"
    "## Scope\n\n<!-- BEGIN derived scope -->\n<!-- END derived scope -->\n"
)
_IGNORED = (
    ".git",
    BACKUPS.as_posix(),
    RENDERED.as_posix(),
    STATE_PATH.with_suffix(".lock").as_posix(),
)


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _leave_work_for_every_migration(root: Path) -> None:
    _write(root, f"{EPICS}/E2-x/index.md", EPIC)
    _write(root, f"{EPICS}/E2-x/F2.1-a.md", FEATURE + STORY)
    _write(root, f"{EPICS}/E2-x/step.sh", "#!/bin/sh\n").chmod(0o755)
    _write(root, f"{EPICS}/E2-x/.DS_Store", "ignored")
    _write(root, "docs/releases/release-3/index.md", RELEASE)
    readme = root / "README.md"
    _write(
        root,
        "README.md",
        readme.read_text(encoding="utf-8") + f"\n[e]({EPICS}/E2-x/index.md)\n",
    )

    state_path = root / STATE_PATH
    state = DocumentUtils.read(state_path)
    state["entries"][".gitignore"] = {
        "path": ".gitignore",
        "kind": "managed",
        "content_hash": "x",
    }
    state["metadata"]["config_provenance"] = {
        "docs.site_dir": {"layer": "defaults", "value": ".docs-site"}
    }
    del state["entries"][".editorconfig"]
    state_path.write_text(
        DocumentUtils.dumps(state, ConfigFormat.JSON), encoding="utf-8"
    )
    (root / ".editorconfig").unlink()

    config = DocumentUtils.read_document(root / CONFIG_PATH)
    config.setdefault("docs", {})["site_dir"] = ".docs-site"
    DocumentUtils.write_document(root / CONFIG_PATH, config)

    pyproject = root / "pyproject.toml"
    pyproject.write_text(
        pyproject.read_text(encoding="utf-8") + "\n[tool.ruff]\nline-length = 88\n",
        encoding="utf-8",
    )


@pytest.fixture
def busy(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Iterator[Path]:
    """A docs-site repository with work for every migration that writes."""
    root = rendered_copy(ArchetypeName.DOCS_SITE)
    monkeypatch.chdir(root)
    git(root, "init", "-q")
    _leave_work_for_every_migration(root)
    _write(root, ".python-version", "3.13\n")
    yield root
    console.set_mode(OutputMode.PLAIN)


def _tree(root: Path) -> dict[str, tuple[str | bytes | None, int]]:
    tree: dict[str, tuple[str | bytes | None, int]] = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if any(
            name == skipped or name.startswith(skipped + "/") for skipped in _IGNORED
        ):
            continue
        if path.is_symlink():
            tree[name] = (str(path.readlink()), path.lstat().st_mode)
        else:
            content = None if path.is_dir() else path.read_bytes()
            tree[name] = (content, path.stat().st_mode)
    return tree


def _files(tree: dict[str, tuple[str | bytes | None, int]]) -> dict[str, object]:
    return {name: value for name, value in tree.items() if value[0] is not None}


def _before_the_moves(name: str) -> str:
    for new, old in MOVES.items():
        if name.startswith(new + "/"):
            return old + name[len(new) :]
    return name


def test_the_footprint_holds_exactly_what_an_apply_writes(
    busy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(busy, "docs/untouched.md", "# Untouched\n")
    instances: list[cycle.Footprint] = []
    init = cycle.Footprint.__init__

    def record(self: cycle.Footprint, *args: Any, **kwargs: Any) -> None:
        instances.append(self)
        init(self, *args, **kwargs)

    monkeypatch.setattr(cycle.Footprint, "__init__", record)
    before = _files(_tree(busy))

    apply()

    (instance,) = instances
    after = {
        _before_the_moves(name): value for name, value in _files(_tree(busy)).items()
    }
    changed = {
        Path(name)
        for name in before.keys() | after.keys()
        if before.get(name) != after.get(name)
    }
    assert changed == instance.paths
    assert Path(".python-version") in instance.paths
    assert Path("docs/untouched.md") not in instance.paths
    state = json.loads((busy / STATE_PATH).read_text(encoding="utf-8"))
    assert ".gitignore" not in state["entries"]


@pytest.mark.parametrize("where", ["migration", "finalize", "checks"])
def test_a_failed_apply_restores_the_tree(
    busy: Path, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    def boom(*args: object, **kwargs: object) -> None:
        raise AppException("boom")

    if where == "migration":
        monkeypatch.setattr(runner.MIGRATIONS[-1], "migrate", boom)
    elif where == "finalize":
        real = generate.generate

        def generate_then_fail(*args: object, **kwargs: object) -> None:
            real(*args, **kwargs)  # pyright: ignore[reportArgumentType]
            raise AppException("boom")

        monkeypatch.setattr(generate, "generate", generate_then_fail)
    else:
        monkeypatch.setattr(output, "fail_on_errors", boom)
    before = _tree(busy)

    with pytest.raises(AppException, match="boom"):
        apply()

    assert _tree(busy) == before


def test_a_failed_apply_leaves_another_writers_docs(
    busy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    guide = _write(busy, "docs/guide.md", "# Guide\n")
    note = busy / "docs/note.md"

    def other_writer(*args: object, **kwargs: object) -> None:
        guide.write_text("# Guide\nmore\n", encoding="utf-8")
        note.write_text("note\n", encoding="utf-8")
        raise AppException("boom")

    monkeypatch.setattr(output, "fail_on_errors", other_writer)
    before = _tree(busy)

    with pytest.raises(AppException, match="boom"):
        apply()

    assert guide.read_text(encoding="utf-8") == "# Guide\nmore\n"
    assert note.read_text(encoding="utf-8") == "note\n"
    after = _tree(busy)
    del after["docs/note.md"]
    after["docs/guide.md"] = before["docs/guide.md"]
    assert after == before


def test_a_blocked_apply_leaves_no_folder_moved(busy: Path) -> None:
    taskfile = busy / "Taskfile.yml"
    taskfile.write_text(
        taskfile.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8"
    )
    before = _tree(busy)

    with pytest.raises(AppException, match="unapproved"):
        apply()

    assert _tree(busy) == before
