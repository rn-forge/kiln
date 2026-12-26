"""`[docs] work = false` turns the work-item model off and leaves its pages alone."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException
from tests.conftest import new_repo, snapshot

from rn_forge.kiln.commands.doctor import doctor
from rn_forge.kiln.commands.generate import docs_generate
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH

EPIC = "docs/specs/epics/E1-E10/E1-x/index.md"
BAD_EPIC = (
    "# E1 — X\n\n|  |  |\n| -- | -- |\n"
    "| **Start Date** | 2026-01-01 |\n| **State** | Bogus |\n"
)
RULES = ["docs/releases/_structure.md", "docs/specs/_structure.md"]


def _born_off(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    archetype: str = ArchetypeName.PYTHON_TOOL,
) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "start.toml").write_text("[docs]\nwork = false\n", encoding="utf-8")
    new_repo(Path("demo"), archetype=archetype, config="start.toml", yes=True)
    return tmp_path / "demo"


def _switch(root: Path, old: str, new: str) -> None:
    config = root / CONFIG_PATH
    text = config.read_text(encoding="utf-8")
    assert f"\n{old}\n" in text
    config.write_text(text.replace(f"\n{old}\n", f"\n{new}\n"), encoding="utf-8")


def _work_pages(root: Path) -> dict[str, bytes]:
    return snapshot(root / "docs" / "specs", root / "docs" / "releases")


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.DOCS_SITE]
)
def test_new_with_work_off_writes_no_work_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, archetype: str
) -> None:
    root = _born_off(tmp_path, monkeypatch, archetype)

    assert not (root / "docs" / "specs").exists()
    assert not (root / "docs" / "releases").exists()
    for name in ("mkdocs.yml", "docs/index.md"):
        text = (root / name).read_text(encoding="utf-8")
        assert "specs/" not in text and "releases/" not in text, name
    assert "docs/specs" not in (root / "AGENTS.md").read_text(encoding="utf-8")
    assert "| `specs/` |" not in (root / "docs/_structure.md").read_text("utf-8")
    releasing = root / "docs/runbooks/releasing.md"
    if releasing.exists():
        assert "release page" not in releasing.read_text(encoding="utf-8")
    assert not re.search(
        r"\bspec",
        (root / "docs/adr/_structure.md")
        .read_text(encoding="utf-8")
        .replace("Keep specifications", ""),
    )
    doctor([root], full=True)


def test_work_off_leaves_an_invalid_work_page_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _born_off(tmp_path, monkeypatch)
    page = root / EPIC
    page.parent.mkdir(parents=True)
    page.write_text(BAD_EPIC + "\n[gone](missing.md)\n", encoding="utf-8")
    before = page.read_bytes()

    docs_generate(root)
    cycle.apply(root)

    assert page.read_bytes() == before
    doctor([root], full=True)


def test_switching_off_keeps_existing_pages(
    rendered_copy: Callable[..., Path],
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    page = root / EPIC
    page.parent.mkdir(parents=True)
    page.write_text(BAD_EPIC, encoding="utf-8")
    before = _work_pages(root)
    _switch(root, "# work = true", "work = false")

    cycle.apply(root)
    docs_generate(root)

    assert _work_pages(root) == before
    assert "specs/" not in (root / "mkdocs.yml").read_text(encoding="utf-8")
    doctor([root], full=True)


def test_a_repository_born_off_can_switch_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _born_off(tmp_path, monkeypatch)
    _switch(root, "work = false", "work = true")

    cycle.apply(root)
    docs_generate(root)

    assert (root / "docs" / "specs" / "index.md").is_file()
    doctor([root], full=True)


def test_switching_back_on_asks_before_retaking_the_rules_pages(
    rendered_copy: Callable[..., Path],
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    _switch(root, "# work = true", "work = false")
    cycle.apply(root)
    _switch(root, "work = false", "work = true")

    with pytest.raises(AppException, match=r"docs/specs/_structure\.md"):
        cycle.apply(root)

    cycle.apply(root, force=RULES)
    doctor([root], full=True)


@pytest.mark.parametrize("check", ["release-evidence", "umbrella-release"])
def test_work_off_refuses_the_checks_that_read_release_pages(
    rendered_copy: Callable[..., Path], check: str
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    _switch(root, "# work = true", "work = false")
    config = root / CONFIG_PATH
    text = config.read_text(encoding="utf-8")
    assert "\n[ci.checks]\n" in text or "\n# [ci.checks]\n" in text
    text = text.replace("\n# [ci.checks]\n", "\n[ci.checks]\n")
    config.write_text(
        text.replace("\n[ci.checks]\n", f"\n[ci.checks]\n{check} = true\n"),
        encoding="utf-8",
    )

    with pytest.raises(AppException, match=rf"{check} needs \[docs\] work"):
        cycle.apply(root)
