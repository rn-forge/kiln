"""`kiln new`: staging, removal and the git repository it leaves."""

from __future__ import annotations
import inspect
import os
import pytest
import shutil
import subprocess
from pathlib import Path
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.paths import PathUtils
from rn_forge.commons.runtime.console import OutputMode, console
from rn_forge.kiln.commands.new import new
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.instructions import scaffold as instructions_scaffold
from tests.conftest import new_repo
from typing import Any
from tests.commands.new_support import _last_json
from rn_forge.kiln.constants import ArchetypeName, STATE_PATH


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`kiln new` stages beneath the current directory; keep that out of the repo."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _reset_console_mode() -> Any:
    yield
    console.set_mode(OutputMode.PLAIN)


def _hashes(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


def _fail_at_the_last_step(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_args: object) -> None:
        raise AppException("boom")

    monkeypatch.setattr(cycle, "record_scaffolded", boom)


def _new_that_fails_at_the_last_step(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fail_at_the_last_step(monkeypatch)
    with pytest.raises(AppException, match="boom"):
        new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)


def test_success_removes_the_working_copy(tmp_path: Path) -> None:
    new_repo(tmp_path / "demo", archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert not (tmp_path / ".staging" / "demo").exists()
    assert not (tmp_path / ".staging").exists()


def test_target_equals_workspace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "out" / "demo"
    workspace = tmp_path / ".staging" / "demo" / "workspace"
    staged: dict[str, bytes] = {}
    record_scaffolded = cycle.record_scaffolded

    def record(root: Path) -> None:
        record_scaffolded(root)
        staged.update(_hashes(workspace))

    monkeypatch.setattr(cycle, "record_scaffolded", record)
    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert staged == _hashes(target)


def test_the_finished_repository_is_moved_not_copied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / ".staging" / "demo" / "workspace"
    copytree = shutil.copytree

    def refuse(src: Any, *args: Any, **kwargs: Any) -> Any:
        if Path(src) == workspace:
            raise AssertionError("the finished repository was copied")
        return copytree(src, *args, **kwargs)

    monkeypatch.setattr(shutil, "copytree", refuse)
    target = tmp_path / "demo"
    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert (target / ".git").is_dir()


def test_a_repository_can_be_created_from_inside_its_empty_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "demo"
    target.mkdir()
    monkeypatch.chdir(target)

    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert (target / "pyproject.toml").is_file()
    assert not (target / ".staging").exists()


def test_another_runs_working_copy_is_kept(tmp_path: Path) -> None:
    other = tmp_path / ".staging" / "other" / "keep"
    other.parent.mkdir(parents=True)
    other.write_text("review state", encoding="utf-8")

    new_repo(tmp_path / "demo", archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert other.read_text(encoding="utf-8") == "review state"
    assert (tmp_path / ".staging" / ".gitignore").read_text(encoding="utf-8") == "/*\n"
    assert not (tmp_path / ".staging" / "demo").exists()


def test_a_copy_that_cannot_be_removed_is_a_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = tmp_path / ".staging" / "demo"
    delete = PathUtils.delete

    def refuse(path: str | Path, **kwargs: Any) -> None:
        if Path(path) == run:
            raise OSError("busy")
        delete(path, **kwargs)

    monkeypatch.setattr(PathUtils, "delete", staticmethod(refuse))
    target = tmp_path / "demo"
    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert (target / ".git").is_dir()
    assert (target / "pyproject.toml").is_file()
    captured = capsys.readouterr()
    # The console wraps long lines.
    printed = (captured.out + captured.err).replace("\n", "")
    assert f"Could not remove {run}" in printed


def test_a_failure_at_the_last_step_leaves_no_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "demo"
    _new_that_fails_at_the_last_step(target, monkeypatch)

    assert not target.exists()
    assert (tmp_path / ".staging" / "demo" / "workspace" / "pyproject.toml").is_file()


def test_a_name_can_be_used_again_after_a_success(tmp_path: Path) -> None:
    target = tmp_path / "demo"
    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    target.rename(tmp_path / "moved")

    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert (target / "pyproject.toml").is_file()


def test_workspace_holds_only_reconciled_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _new_that_fails_at_the_last_step(tmp_path / "demo", monkeypatch)

    run = tmp_path / ".staging" / "demo"
    raw = (run / "backend" / "pyproject.toml").read_text(encoding="utf-8")
    assembled = (run / "workspace" / "pyproject.toml").read_text(encoding="utf-8")
    assert raw != assembled
    assert "[tool.pyright]" in assembled
    assert "[tool.pyright]" not in raw
    assert not (run / "backend" / ".rn-forge").exists()
    assert not (run / "backend" / "README.md").exists()


def test_staging_is_ignored_inside_a_git_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    _new_that_fails_at_the_last_step(tmp_path / "demo", monkeypatch)

    check = subprocess.run(
        ["git", "check-ignore", ".staging/demo/workspace"], cwd=tmp_path, check=False
    )
    assert check.returncode == 0
    assert not (tmp_path / ".gitignore").exists()


@pytest.mark.parametrize("target_exists", [False, True])
def test_failure_retains_staging_and_writes_no_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target_exists: bool
) -> None:
    def boom(*_args: object) -> None:
        raise AppException("boom")

    monkeypatch.setattr(instructions_scaffold, "scaffold", boom)
    target = tmp_path / "demo"
    if target_exists:
        target.mkdir()

    with pytest.raises(AppException, match="boom"):
        new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert (tmp_path / ".staging" / "demo" / "backend" / "pyproject.toml").is_file()
    assert target.exists() is target_exists
    assert not target_exists or list(target.iterdir()) == []


def test_existing_staging_is_refused_untouched(tmp_path: Path) -> None:
    run = tmp_path / ".staging" / "demo"
    run.mkdir(parents=True)
    (run / "keep").write_text("review state", encoding="utf-8")

    with pytest.raises(AppException, match="already exists"):
        new_repo(tmp_path / "demo", archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert [p.name for p in run.iterdir()] == ["keep"]
    assert not (tmp_path / "demo").exists()


def test_success_leaves_a_git_repository_without_commits(
    tmp_path: Path,
) -> None:
    target = tmp_path / "demo"
    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    top = subprocess.run(
        ["git", "-C", str(target), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert Path(top).resolve() == target.resolve()
    head = subprocess.run(
        ["git", "-C", str(target), "rev-parse", "--verify", "HEAD"],
        capture_output=True,
        check=False,
    )
    assert head.returncode != 0
    remotes = subprocess.run(
        ["git", "-C", str(target), "remote"], capture_output=True, text=True
    )
    assert remotes.stdout == ""


def test_dry_run_writes_no_git(tmp_path: Path) -> None:
    target = tmp_path / "preview"
    new_repo(target, archetype=ArchetypeName.PYTHON_TOOL, yes=True, dry_run=True)
    assert not target.exists()


def test_failure_or_refusal_creates_no_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    full = tmp_path / "full"
    full.mkdir()
    (full / "x").write_text("x", encoding="utf-8")
    with pytest.raises(AppException):
        new_repo(full, archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    assert not (full / ".git").exists()

    def boom(*_args: object) -> None:
        raise AppException("boom")

    monkeypatch.setattr(instructions_scaffold, "scaffold", boom)
    failed = tmp_path / "failed"
    with pytest.raises(AppException, match="boom"):
        new_repo(failed, archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    assert not (failed / ".git").exists()


def test_json_plan_does_not_list_git(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    new_repo(
        tmp_path / "demo", archetype=ArchetypeName.PYTHON_TOOL, yes=True, json=True
    )
    payload = _last_json(capsys)
    assert not any(".git" in str(row).split("/") for row in payload["artifacts"])


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_LIB, ArchetypeName.PYTHON_APP]
)
def test_other_archetypes_get_git(tmp_path: Path, archetype: str) -> None:
    new_repo(tmp_path / "demo", archetype=archetype, yes=True)
    assert (tmp_path / "demo" / ".git").is_dir()


def test_no_retention_or_cleanup_flag_and_no_rnf_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert set(inspect.signature(new).parameters) == {
        "directory",
        "archetype",
        "backend",
        "frontend",
        "module",
        "config",
        "owner",
        "allow_untested",
        "dry_run",
        "yes",
        "json",
    }

    seen: list[bool] = []

    def stop(*_args: object) -> None:
        seen.append("RNF_HOME" in os.environ)
        raise AppException("stop")

    monkeypatch.delenv("RNF_HOME", raising=False)
    monkeypatch.setattr(instructions_scaffold, "scaffold", stop)
    with pytest.raises(AppException, match="stop"):
        new_repo(tmp_path / "demo", archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    assert seen == [False]
