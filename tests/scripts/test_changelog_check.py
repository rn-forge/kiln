"""A golden snapshot change needs a changelog line."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln.constants import ArchetypeName
from tests.conftest import git

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "changelog_check.py"
CELL = "tests/fixtures/snapshots/python-app/a.txt"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("changelog_check", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["changelog_check"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def check() -> ModuleType:
    return _load()


@pytest.fixture
def origin(tmp_path: Path) -> Path:
    repo = tmp_path / "origin"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    _write(repo, CELL, "one\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n## [Unreleased]\n\n- old\n")
    _commit(repo, "base")
    return repo


@pytest.fixture
def work(origin: Path, tmp_path: Path) -> Path:
    repo = tmp_path / "work"
    git(tmp_path, "clone", "-q", str(origin), str(repo))
    git(repo, "checkout", "-q", "-b", "feature")
    return repo


@pytest.fixture(autouse=True)
def _no_base_ref(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)


def _write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(repo: Path, message: str) -> None:
    git(repo, "add", "--all")
    git(repo, "commit", "-q", "-m", message)


def _change_cell(repo: Path) -> None:
    _write(repo, CELL, "two\n")


def test_a_snapshot_change_without_a_changelog_line_is_reported(
    check: ModuleType, work: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _change_cell(work)

    assert check.main(work) == 1
    assert "changelog.snapshot-unrecorded: python-app:" in capsys.readouterr().err


def test_a_new_unreleased_line_passes(check: ModuleType, work: Path) -> None:
    _change_cell(work)
    _write(work, "CHANGELOG.md", "# Changelog\n\n## [Unreleased]\n\n- old\n- new\n")

    assert check.main(work) == 0


def test_an_untracked_snapshot_file_counts(
    check: ModuleType, work: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(work, "tests/fixtures/snapshots/node-lib/b.txt", "b\n")

    assert check.main(work) == 1
    assert ArchetypeName.NODE_LIB in capsys.readouterr().err


def test_lines_stamped_into_a_new_version_pass(check: ModuleType, work: Path) -> None:
    _change_cell(work)
    _write(
        work,
        "CHANGELOG.md",
        "# Changelog\n\n## [Unreleased]\n\n## [1.0.0] - 2027-01-01\n\n- old\n- new\n",
    )

    assert check.main(work) == 0


def test_no_snapshot_change_passes(check: ModuleType, work: Path) -> None:
    assert check.main(work) == 0


def test_a_shallow_clone_fetches_the_base(
    check: ModuleType, origin: Path, work: Path, tmp_path: Path
) -> None:
    _change_cell(work)
    _commit(work, "change")
    git(work, "push", "-q", "origin", "feature")
    shallow = tmp_path / "shallow"
    git(
        tmp_path,
        "clone",
        "-q",
        "--depth=1",
        "--branch",
        "feature",
        f"file://{origin}",
        str(shallow),
    )

    assert check.main(shallow) == 1


def test_no_base_fails(
    check: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "lonely"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    _write(repo, CELL, "one\n")
    _commit(repo, "base")

    assert check.main(repo) == 2
    assert "no base to compare with" in capsys.readouterr().err


def test_the_base_branch_comes_from_the_environment(
    check: ModuleType, origin: Path, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(origin, "checkout", "-q", "-b", "release")
    _change_cell(origin)
    _commit(origin, "change")
    git(origin, "checkout", "-q", "main")
    git(work, "fetch", "-q", "origin")
    git(work, "checkout", "-q", "-B", "feature", "origin/release")

    assert check.main(work) == 1
    monkeypatch.setenv("GITHUB_BASE_REF", "release")
    assert check.main(work) == 0


def test_root_lint_runs_the_check() -> None:
    root = YamlUtils.load((ROOT / "Taskfile.yml").read_text(encoding="utf-8"))

    assert {"task": "self:lint:changelog"} in root["tasks"]["lint"]["cmds"]
