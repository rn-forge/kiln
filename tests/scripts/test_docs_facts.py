"""A rewritten page's lost facts are listed."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.conftest import git

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "docs_facts.py"
FEATURE = "docs/specs/epics/E1-E10/E1-x/F1.1-x.md"
PAGE = "docs/page.md"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("docs_facts", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["docs_facts"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def facts() -> ModuleType:
    return _load()


def _write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _repo(root: Path, name: str, text: str) -> Path:
    """A repository under *root* with *text* committed at *name*."""
    repo = root / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    _write(repo, name, text)
    git(repo, "add", "--all")
    git(repo, "commit", "-q", "-m", "base")
    return repo


def _compare(
    facts: ModuleType,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    page: str = PAGE,
) -> list[str]:
    """The lines printed under the page's path."""
    assert facts.main(["--repo", str(repo), "HEAD", page]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == page
    return lines[1:]


def _feature(state: str, story_state: str, acceptance: list[str]) -> str:
    items = "".join(f"- {item}\n" for item in acceptance)
    return (
        "# F1.1 — X\n\nAn introduction.\n\n"
        f"|  |  |\n| -- | -- |\n| **State** | {state} |\n\n"
        "## S1.1.1 — Y\n\n"
        f"**State:** {story_state}\n\n"
        f"**Acceptance:**\n\n{items}"
    )


def test_a_dropped_command_is_listed(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, PAGE, "Run:\n\n```sh\ntask setup\ntask lint\n```\n")
    _write(repo, PAGE, "Run:\n\n```sh\ntask setup\n```\n")

    assert _compare(facts, repo, capsys) == ["  command: task lint"]


def test_a_changed_number_is_listed(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, PAGE, "The limit is 300 words.\n")
    _write(repo, PAGE, "The limit is 450 words.\n")

    assert _compare(facts, repo, capsys) == ["  number: 300"]


def test_a_reworded_and_rewrapped_page_drops_nothing(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(
        tmp_path,
        PAGE,
        "Run `task kiln:apply` then read [the log](adr/index.md). ADR-0003\n"
        "was accepted on 2026-12-27 with 2 records, for S1.2.3 and F1.2 of E1.\n",
    )
    _write(
        repo,
        PAGE,
        "For E1, F1.2 and S1.2.3: 2 records,\naccepted 2026-12-27 (ADR-0003).\n\n"
        "See [decisions](adr/index.md) after `task\nkiln:apply`.\n",
    )

    assert _compare(facts, repo, capsys) == ["  nothing dropped"]


def test_a_new_page_is_reported_as_new(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, PAGE, "old\n")
    _write(repo, "docs/new.md", "`fresh`\n")

    assert _compare(facts, repo, capsys, "docs/new.md") == ["  new page"]


def test_a_derived_region_is_ignored(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    region = "<!-- BEGIN derived stories -->\n{}\n<!-- END derived stories -->\n"
    repo = _repo(tmp_path, PAGE, region.format("**Stories:** 2 `New`"))
    _write(repo, PAGE, region.format("**Stories:** none"))

    assert _compare(facts, repo, capsys) == ["  nothing dropped"]


def test_a_changed_story_state_is_reported(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, FEATURE, _feature("New", "New", ["one"]))
    _write(repo, FEATURE, _feature("Closed", "Closed (2026-12-27)", ["one"]))

    assert _compare(facts, repo, capsys, FEATURE) == [
        "  changed: S1.1.1 state: New -> Closed (2026-12-27)",
        "  changed: State: New -> Closed",
    ]


def test_a_missing_acceptance_line_is_reported(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, FEATURE, _feature("New", "New", ["one", "two\n  - sub"]))
    _write(repo, FEATURE, _feature("New", "New", ["one and two"]))

    assert _compare(facts, repo, capsys, FEATURE) == [
        "  changed: S1.1.1 acceptance lines: 2 -> 1"
    ]


def test_a_fact_inside_code_is_not_listed_twice(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, PAGE, "Run `task x 12`.\n")
    _write(repo, PAGE, "Run it.\n")

    assert _compare(facts, repo, capsys) == ["  code: task x 12"]


def test_another_repository_can_be_compared(
    facts: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _repo(tmp_path, PAGE, "[x](gone.md)\n")
    _write(repo, PAGE, "x\n")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    assert _compare(facts, repo, capsys) == ["  link: gone.md"]


def test_an_unknown_ref_exits_2(
    facts: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, PAGE, "old\n")

    assert facts.main(["--repo", str(repo), "no-such-ref", PAGE]) == 2
    assert "no-such-ref" in capsys.readouterr().err


@pytest.mark.parametrize("page", ["docs/absent.md", "../outside.md"])
def test_a_page_that_cannot_be_read_exits_2(
    facts: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    page: str,
) -> None:
    repo = _repo(tmp_path, PAGE, "old\n")
    _write(tmp_path, "outside.md", "x\n")

    assert facts.main(["--repo", str(repo), "HEAD", page]) == 2
    assert page in capsys.readouterr().err
