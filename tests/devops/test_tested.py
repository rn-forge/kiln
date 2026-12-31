"""Tests for the memory of the code on which every test has passed."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from rn_forge.kiln.devops import cli, proc, tested

REAL_RUN = proc.run


class Versions:
    """What the Python and Node lookups answer, and the other commands run."""

    python = "3.14"
    node = "v24.1.0"
    suite_status: dict[str, int] = {}

    def __init__(self) -> None:
        self.suites: list[list[str]] = []
        self.suite_status = {}

    def run(
        self, command: Sequence[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        command = list(command)
        if command[0] == "git":
            return REAL_RUN(command, **kwargs)
        if command[0] == "node":
            return subprocess.CompletedProcess(command, 0, self.node + "\n", "")
        if command[:3] == ["uv", "run", "--no-sync"]:
            return subprocess.CompletedProcess(command, 0, self.python + "\n", "")
        assert command[:3] == ["uv", "run", "pytest"], command
        self.suites.append(command[3:])
        status = self.suite_status.get(command[-1], 0)
        return subprocess.CompletedProcess(command, status, "", "")


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def _write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(root: Path) -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c")


@pytest.fixture
def versions(monkeypatch: pytest.MonkeyPatch) -> Versions:
    found = Versions()
    monkeypatch.setattr(tested.proc, "run", found.run)
    return found


@pytest.fixture
def repo(tmp_path: Path, versions: Versions) -> Path:
    root = tmp_path / "repo"
    for name, text in {
        "pyproject.toml": '[project]\nname = "demo"\nversion = "0.1.0"\n',
        "src/a.py": "A = 1\n",
        "docs/index.md": "# Docs\n",
        "README.md": "# Demo\n",
        ".gitignore": "ignored.txt\n",
    }.items():
        _write(root, name, text)
    _git(root, "init", "-q")
    _commit(root)
    return root


def test_documentation_does_not_change_the_fingerprint(repo: Path) -> None:
    before = tested.fingerprint(repo)
    assert before is not None
    _write(repo, "docs/index.md", "# Other\n")
    _write(repo, "README.md", "# Other\n")
    _write(repo, "ignored.txt", "x\n")
    assert tested.fingerprint(repo) == before


@pytest.mark.parametrize(
    "change",
    [
        lambda root: _write(root, "src/a.py", "A = 2\n"),
        lambda root: _write(root, "src/b.py", "B = 1\n"),
        lambda root: (root / "src/a.py").unlink(),
        lambda root: (root / "src/a.py").chmod(0o755),
    ],
    ids=["edited", "untracked", "deleted", "executable"],
)
def test_any_other_file_changes_the_fingerprint(
    repo: Path, change: Callable[[Path], object]
) -> None:
    before = tested.fingerprint(repo)
    change(repo)
    assert tested.fingerprint(repo) not in (None, before)


def test_a_fixtures_documentation_changes_the_fingerprint(repo: Path) -> None:
    _write(repo, "tests/fixtures/x/pyproject.toml", '[project]\nname = "x"\n')
    _commit(repo)
    before = tested.fingerprint(repo)
    _write(repo, "tests/fixtures/x/docs/index.md", "# X\n")
    assert tested.fingerprint(repo) not in (None, before)


def test_a_members_documentation_does_not_change_the_fingerprint(
    repo: Path,
) -> None:
    _write(repo, "pyproject.toml", '[tool.uv.workspace]\nmembers = ["packages/*"]\n')
    _write(repo, "packages/alpha/pyproject.toml", '[project]\nname = "alpha"\n')
    _commit(repo)
    before = tested.fingerprint(repo)
    assert before is not None
    _write(repo, "packages/alpha/docs/index.md", "# Alpha\n")
    assert tested.fingerprint(repo) == before


def test_another_python_or_node_changes_the_fingerprint(
    repo: Path, versions: Versions
) -> None:
    versions.python, versions.node = "3.13", "v24.1.0"
    base = tested.fingerprint(repo)
    versions.python = "3.14"
    assert tested.fingerprint(repo) != base
    versions.python, versions.node = "3.13", "v26.1.0"
    assert tested.fingerprint(repo) != base
    versions.node = "v24.2.0"
    assert tested.fingerprint(repo) == base


def test_a_pass_counts_in_every_worktree(repo: Path, tmp_path: Path) -> None:
    key = tested.fingerprint(repo)
    assert key is not None
    assert not tested.passed(repo, key)
    assert tested.store(repo, key)
    other = tmp_path / "other"
    _git(repo, "worktree", "add", "-q", str(other))
    assert tested.fingerprint(other) == key
    assert tested.passed(other, key)


def test_a_pass_is_not_stored_when_the_code_changed(repo: Path) -> None:
    key = tested.fingerprint(repo)
    assert key is not None
    _write(repo, "src/a.py", "A = 2\n")
    assert not tested.store(repo, key)
    assert not tested.passed(repo, key)


def test_no_fingerprint_outside_a_git_repository(
    tmp_path: Path, versions: Versions, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", os.fspath(tmp_path.parent))
    assert tested.fingerprint(tmp_path) is None


@pytest.fixture
def command(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(repo)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    return repo


@pytest.mark.parametrize(("name", "value"), [("CI", "true"), ("PYTEST_ADDOPTS", "-x")])
def test_key_prints_nothing_when_a_pass_would_prove_less(
    command: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    name: str,
    value: str,
) -> None:
    monkeypatch.setenv(name, value)
    assert cli.main(["tested", "key"]) == 0
    assert capsys.readouterr().out == ""


def test_key_prints_passed_after_a_store(
    command: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["tested", "key"]) == 0
    key = capsys.readouterr().out.strip()
    assert key == tested.fingerprint(command)
    assert cli.main(["tested", "store", key]) == 0
    assert cli.main(["tested", "key"]) == 0
    assert capsys.readouterr().out.strip() == "passed"


def test_store_says_so_when_the_code_changed(
    command: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["tested", "store", "abc"]) == 0
    assert capsys.readouterr().out == (
        "The code changed while the tests ran, so this pass is not remembered.\n"
    )


def test_store_needs_a_fingerprint(command: Path) -> None:
    assert cli.main(["tested", "store"]) == 2


def test_suites_runs_each_declared_suite_and_returns_a_failure(
    command: Path, versions: Versions, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(
        command,
        "pyproject.toml",
        '[project]\nname = "demo"\n\n[tool.workspace-ci.suites]\n'
        'docs = ["-m", "docs"]\nslow = ["-m", "slow"]\n',
    )
    versions.suite_status = {"docs": 3}
    assert cli.main(["tested", "suites"]) == 3
    assert versions.suites == [["-m", "docs"], ["-m", "slow"]]
    assert capsys.readouterr().out == (
        "Skipped the tests: every one has already passed on this code. "
        "To run them, use: task test\n"
        "Running the suites this repository declares: docs, slow\n"
    )


@pytest.mark.parametrize(("status", "expected"), [(0, 0), (5, 0), (3, 3)])
def test_quick_suites_leave_out_their_slow_tests(
    command: Path, versions: Versions, status: int, expected: int
) -> None:
    _write(
        command,
        "pyproject.toml",
        '[project]\nname = "demo"\n\n[tool.workspace-ci.suites]\n'
        'docs = ["-m", "docs"]\n',
    )
    versions.suite_status = {"(docs) and not slow": status}
    assert cli.main(["tested", "suites", "--quick"]) == expected
    assert versions.suites == [["-m", "docs", "-m", "(docs) and not slow"]]
