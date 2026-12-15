"""`kiln diff`: inspection.

Built over the same rendered-repo fixture as `test_apply.py` — already scaffolded and passing, so no `uv init` is
needed.
"""

from __future__ import annotations

import inspect
import json
import subprocess
from collections.abc import Callable
import shutil
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import snapshot

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln import commands
from rn_forge.kiln.modules.core import cycle
from rn_forge.kiln.constants import ArchetypeName


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def _last_json(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    out = capsys.readouterr().out.strip().splitlines()
    return json.loads(out[-1])


def _edit_taskfile(repo: Path) -> None:
    target = repo / "Taskfile.yml"
    target.write_text(
        target.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )


def test_clean_repo_diff_prints_nothing_and_exits_0(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commands.diff()
    assert capsys.readouterr().out == ""


def test_edited_artifact_diff_names_the_path_and_raises(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _edit_taskfile(repo)
    with pytest.raises(AppException):
        commands.diff()
    out = capsys.readouterr().out
    assert "Taskfile.yml" in out
    assert "# edit" in out


def test_diff_limits_to_the_named_paths(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _edit_taskfile(repo)
    editorconfig = repo / ".editorconfig"
    editorconfig.write_text(
        editorconfig.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )
    gitignore = repo / ".gitignore"
    gitignore.write_text(
        gitignore.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )

    with pytest.raises(AppException, match="differ"):
        commands.diff([Path("Taskfile.yml"), Path(".editorconfig")], json=True)
    paths = [row["path"] for row in _last_json(capsys)["diffs"]]
    assert sorted(paths) == [".editorconfig", "Taskfile.yml"]


def test_an_unknown_path_is_refused_by_name(repo: Path) -> None:
    with pytest.raises(AppException, match=r"diff\.unknown-path.*nope\.txt"):
        commands.diff([Path("nope.txt")])
    key = next(c.key for c in cycle.prepare(repo).plan.changes if c.key != c.path)
    with pytest.raises(AppException, match="diff.unknown-path"):
        commands.diff([Path(key)])


@pytest.fixture
def reference(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_LIB, "reference")
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


@pytest.fixture
def old(tmp_path: Path, reference: Path) -> Path:
    root = tmp_path / "old"
    (root / "docs").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    (root / "Taskfile.yml").write_text("version: '3'\n", encoding="utf-8")
    (root / ".gitignore").write_text("own\n", encoding="utf-8")
    (root / "docs" / "index.md").write_text("own\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("own\n", encoding="utf-8")
    shutil.copyfile(reference / "README.md", root / "README.md")
    (root / "legacy.yml").write_text("x: 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


def test_every_class_is_reported_once(
    reference: Path, old: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commands.diff(old=str(old), json=True)
    rows = _last_json(capsys)["inventory"]
    got = {(r["path"], r["kind"], r["status"]) for r in rows}
    assert len(rows) == len({r["path"] for r in rows})
    assert {
        ("Taskfile.yml", "managed", "differs"),
        (".gitignore", "block", "differs"),
        ("docs/index.md", "seeded", "differs"),
        ("pyproject.toml", "scaffolded", "differs"),
        ("README.md", "scaffolded", "same"),
        ("legacy.yml", "old-only", "old-only"),
        (".editorconfig", "managed", "reference-only"),
    } <= got


def test_old_only_rows_come_last_in_plain_output(
    reference: Path, old: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commands.diff(old=str(old))
    lines = capsys.readouterr().out.strip().splitlines()
    body, summary = lines[:-1], lines[-1]
    assert body[-1].split()[-1] == "legacy.yml"
    order = ("managed", "block", "seeded", "scaffolded", "old-only")
    kinds = [order.index(line.split()[0]) for line in body]
    assert kinds == sorted(kinds)
    for kind in order:
        assert kind in summary
    assert summary.endswith("1 old-only")


def test_diff_writes_nothing(reference: Path, old: Path) -> None:
    before = snapshot(reference, old)
    commands.diff(old=str(old))
    assert snapshot(reference, old) == before


def test_exits_zero_with_differences(reference: Path, old: Path) -> None:
    commands.diff(old=str(old))


def test_config_and_state_are_not_rows(
    reference: Path, old: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commands.diff(old=str(old), json=True)
    rows = _last_json(capsys)["inventory"]
    assert rows
    assert not [r for r in rows if r["path"].startswith(".rn-forge/kiln/")]


def test_a_directory_that_is_not_a_git_repository_is_refused(
    reference: Path, tmp_path: Path
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(AppException, match="inventory.not-a-git-repo"):
        commands.diff(old=str(plain))


def test_old_with_paths_is_refused(reference: Path, old: Path) -> None:
    with pytest.raises(AppException, match="inventory.paths-with-old"):
        commands.diff([Path("README.md")], old=str(old))


def test_old_is_an_option() -> None:
    assert list(inspect.signature(commands.diff).parameters) == [
        "paths",
        "old",
        "json",
    ]
    assert "--old" in (commands.diff.__doc__ or "")
