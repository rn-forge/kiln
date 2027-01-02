"""Launching and applying a repository upgrade."""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import tomllib
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils
from rn_forge.commons.runtime.console import OutputMode, console
from rn_forge.commons.runtime.subprocess import Process

from rn_forge.kiln.constants import (
    ArchetypeName,
    BACKUPS,
    CONFIG_PATH,
    STATE_PATH,
)
from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.commands.upgrade import upgrade
from rn_forge.kiln.commands import output
from rn_forge.kiln.main import app
from rn_forge.kiln.modules.core import process
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.composition import catalog
from rn_forge.kiln.composition.catalog import set_paths

from tests.conftest import git
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.migrations import runner

STATE = STATE_PATH
OLD_RANGE = "rn-forge-commons>=0.9.0,<0.10"
LOCK = Path("uv.lock")
OLD_NGKIT = (
    "https://github.com/rn-forge/ngkit/releases/download/v0.4.0/rn-forge-ng-0.4.0.tgz"
)
FLAGS = {
    "repository": {
        "name": "demo",
        "owner": "rn-forge",
        "archetype": ArchetypeName.PYTHON_APP,
    }
}


def _write_layer(path: Path, document: dict[str, object]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DocumentUtils.dumps(document, ConfigFormat.TOML), encoding="utf-8")
    return path


def _dependencies(root: Path, requirement: str) -> None:
    path = root / "pyproject.toml"
    document = DocumentUtils.read_document(path)
    document["project"]["dependencies"] = [requirement]
    DocumentUtils.write_document(path, document)


def _commit(root: Path, message: str) -> None:
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)


def _files(root: Path) -> dict[str, bytes]:
    return {
        name: (root / name).read_bytes()
        for name in git(
            root, "ls-files", "--cached", "--others", "--exclude-standard"
        ).splitlines()
    }


def _set_track(root: Path) -> None:
    path = root / CONFIG_PATH
    document = DocumentUtils.read_document(path)
    document.setdefault("kiln", {})["track"] = "feature/v1"
    DocumentUtils.write_document(path, document)
    _commit(root, "track kiln branch")


@dataclass
class Repo:
    root: Path
    calls: list[tuple[str | Path, ...]] = field(default_factory=list)
    exit_codes: dict[tuple[str | Path, ...], list[int]] = field(default_factory=dict)
    before_validate: Callable[[], None] | None = None
    raises: dict[tuple[str | Path, ...], BaseException] = field(default_factory=dict)
    update_lock: bool = False
    task_envs: list[dict[str, str]] = field(default_factory=list)
    redirects: list[bool] = field(default_factory=list)

    @property
    def task_calls(self) -> list[tuple[str | Path, ...]]:
        return [args for args in self.calls if args[0] == "task"]

    @property
    def ref(self) -> str:
        return DocumentUtils.read(self.root / CONFIG_PATH)["kiln"]["ref"]

    @property
    def dependencies(self) -> list[str]:
        return DocumentUtils.read(self.root / "pyproject.toml")["project"][
            "dependencies"
        ]


def _install_fakes(root: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    repo = Repo(root)
    run = process.run

    def fake_run(
        label: str, *args: str | Path, **kwargs: Any
    ) -> Process | SimpleNamespace:
        if args[0] not in {"task", "uvx", "pnpm"}:
            return run(label, *args, **kwargs)
        repo.calls.append(args)
        if args[0] == "task":
            repo.task_envs.append(kwargs.pop("env", None))
            repo.redirects.append(kwargs.pop("stdout_to_stderr", False))
        assert kwargs == {
            "cwd": root.resolve(),
            "check": False,
            "capture_output": False,
        }
        codes = repo.exit_codes.get(args if args[0] != "uvx" else ("uvx",))
        if (
            args == ("task", "setup")
            and repo.update_lock
            and repo.task_calls.count(args) == 1
        ):
            (root / LOCK).write_text("new lock", encoding="utf-8")
        if args == ("task", "validate") and repo.before_validate is not None:
            repo.before_validate()
        if args in repo.raises:
            raise repo.raises[args]
        return SimpleNamespace(
            return_code=codes.pop(0) if codes else 0, stdout="", stderr=""
        )

    monkeypatch.setattr(process, "run", fake_run)
    return repo


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Iterator[Repo]:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    monkeypatch.chdir(root)
    upgrade("a" * 40, pin_only=True)
    cycle.apply(root)
    _dependencies(root, OLD_RANGE)
    (root / LOCK).write_text("old lock", encoding="utf-8")
    git(root, "init", "-q")
    _commit(root, "base")

    yield _install_fakes(root, monkeypatch)
    console.set_mode(OutputMode.PLAIN)


@pytest.fixture
def sparse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Repo]:
    root = tmp_path / "repo"
    root.mkdir()
    flags = {**FLAGS, "ci": {"sonar": False}}
    config = ConfigManager().resolve(flags=flags)
    catalog.write(root, config)
    cycle.apply(root)
    monkeypatch.chdir(root)
    git(root, "init", "-q")
    _commit(root, "base")

    yield _install_fakes(root, monkeypatch)
    console.set_mode(OutputMode.PLAIN)


def _dispatch(ref: str, *options: str) -> tuple[str, ...]:
    return (
        "uvx",
        "--from",
        f"rn-forge-kiln @ git+https://github.com/rn-forge/kiln@{ref}",
        "kiln",
        "repo-upgrade",
        "--target-ref",
        ref,
        *options,
    )


def test_upgrade_dispatches_to_the_resolved_kiln(
    repo: Repo, kiln_remote_sha: str
) -> None:
    before = _files(repo.root)
    upgrade("feature/v1")
    assert repo.calls == [_dispatch(kiln_remote_sha, "--target-track", "feature/v1")]
    assert _files(repo.root) == before


def test_upgrade_with_a_tag_passes_its_commit_and_track(
    repo: Repo, kiln_remote_sha: str
) -> None:
    _set_track(repo.root)
    upgrade("v0.0.1")
    assert repo.calls == [_dispatch(kiln_remote_sha, "--target-track", "v0.0.1")]


def test_a_tag_dispatched_by_name_is_pinned_by_commit(
    repo: Repo, kiln_remote_sha: str
) -> None:
    upgrade(target_ref="v0.0.1")
    table = DocumentUtils.read(repo.root / CONFIG_PATH)["kiln"]
    assert (table["ref"], table["track"]) == (kiln_remote_sha, "v0.0.1")


def test_upgrade_without_a_ref_follows_track(repo: Repo, kiln_remote_sha: str) -> None:
    _set_track(repo.root)
    upgrade(force=True)
    assert repo.calls == [
        _dispatch(kiln_remote_sha, "--target-track", "feature/v1", "--force")
    ]


def test_upgrade_reports_a_failing_target(repo: Repo, kiln_remote_sha: str) -> None:
    repo.exit_codes[("uvx",)] = [2]
    before = _files(repo.root)
    with pytest.raises(
        AppException, match=rf"upgrade.target-failed: .*{kiln_remote_sha} exited 2"
    ):
        upgrade(kiln_remote_sha)
    assert _files(repo.root) == before


def test_target_applies_pins_and_validates(repo: Repo, kiln_remote_sha: str) -> None:
    state = (repo.root / STATE).read_bytes()

    def observe_candidate() -> None:
        assert repo.ref == kiln_remote_sha
        assert (repo.root / STATE).read_bytes() != state
        assert repo.dependencies == [OLD_RANGE]

    repo.before_validate = observe_candidate
    upgrade(target_ref=kiln_remote_sha, target_track="feature/v1")
    assert repo.ref == kiln_remote_sha
    assert DocumentUtils.read(repo.root / CONFIG_PATH)["kiln"]["track"] == "feature/v1"
    assert repo.dependencies == [OLD_RANGE]
    assert repo.task_calls == [
        ("task", "setup"),
        ("task", "format"),
        ("task", "validate"),
    ]


def test_target_that_changes_nothing_skips_the_gate(
    repo: Repo, kiln_remote_sha: str
) -> None:
    upgrade(target_ref=kiln_remote_sha)
    _commit(repo.root, "upgraded")
    repo.calls.clear()
    before = _files(repo.root)
    upgrade(target_ref=kiln_remote_sha)
    assert repo.task_calls == []
    assert _files(repo.root) == before


def test_target_leaves_rn_forge_and_ngkit_requirements_alone(
    repo: Repo, kiln_remote_sha: str
) -> None:
    package = repo.root / "package.json"
    package.write_text(
        json.dumps(
            {
                "dependencies": {
                    "@rn-forge/ng": OLD_NGKIT,
                    "@rn-forge/ng-tailwind": "^0.8.0",
                }
            }
        ),
        encoding="utf-8",
    )
    _commit(repo.root, "old ngkit")
    before = package.read_bytes()

    upgrade(target_ref=kiln_remote_sha)

    assert repo.dependencies == [OLD_RANGE]
    assert package.read_bytes() == before
    assert repo.calls == [
        ("task", "setup"),
        ("task", "format"),
        ("task", "validate"),
    ]


def _warnings(printed: str) -> int:
    return " ".join(printed.split()).count("Do not edit this repository")


def test_an_upgrade_warns_before_it_changes_a_file(
    repo: Repo,
    kiln_remote_sha: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    module = importlib.import_module("rn_forge.kiln.commands.upgrade")
    real = module._pin
    before_pin: list[str] = []
    capsys.readouterr()

    def observe(*args: Any) -> str:
        captured = capsys.readouterr()
        before_pin.append(captured.out + captured.err)
        return real(*args)

    monkeypatch.setattr(module, "_pin", observe)
    upgrade(target_ref=kiln_remote_sha)

    captured = capsys.readouterr()
    (printed,) = before_pin
    assert _warnings(printed) == 1
    assert _warnings(captured.out + captured.err) == 0


def test_a_refused_upgrade_does_not_warn(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo.root / "untracked.txt").write_text("keep me", encoding="utf-8")
    capsys.readouterr()
    with pytest.raises(AppException, match="upgrade.dirty"):
        upgrade(target_ref=kiln_remote_sha)

    captured = capsys.readouterr()
    assert _warnings(captured.out + captured.err) == 0


def test_moving_only_the_pin_does_not_warn(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    upgrade(kiln_remote_sha, pin_only=True)

    captured = capsys.readouterr()
    assert _warnings(captured.out + captured.err) == 0


def test_an_upgrade_in_json_mode_prints_no_warning(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    console.set_mode(OutputMode.JSON)
    upgrade(target_ref=kiln_remote_sha)

    captured = capsys.readouterr()
    assert _warnings(captured.err) == 0
    assert isinstance(json.loads(captured.out), dict)


def test_target_refuses_an_untracked_tree_unchanged(
    repo: Repo, kiln_remote_sha: str
) -> None:
    (repo.root / "untracked.txt").write_text("keep me", encoding="utf-8")
    before = _files(repo.root)
    with pytest.raises(AppException, match="upgrade.dirty"):
        upgrade(target_ref=kiln_remote_sha)
    assert _files(repo.root) == before
    assert repo.task_calls == []


def test_target_leaves_a_blocked_plan_unchanged(
    repo: Repo, kiln_remote_sha: str
) -> None:
    (repo.root / ".editorconfig").write_text("root = false\n", encoding="utf-8")
    _commit(repo.root, "drift")
    before = _files(repo.root)
    with pytest.raises(AppException, match="unapproved"):
        upgrade(target_ref=kiln_remote_sha)
    assert _files(repo.root) == before
    assert repo.task_calls == []


def test_target_leaves_other_writers_docs_after_failed_validate(
    repo: Repo, kiln_remote_sha: str
) -> None:
    guide = repo.root / "docs/guide.md"
    guide.parent.mkdir(exist_ok=True)
    guide.write_text("# Guide\n", encoding="utf-8")
    _commit(repo.root, "guide")
    before = _files(repo.root)
    note = repo.root / "docs/scratch-note.md"

    def other_writer() -> None:
        note.write_text("note\n", encoding="utf-8")
        guide.write_text("# Guide\nmore\n", encoding="utf-8")

    repo.before_validate = other_writer
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed: task validate failed"):
        upgrade(target_ref=kiln_remote_sha)

    assert note.read_text(encoding="utf-8") == "note\n"
    assert guide.read_text(encoding="utf-8") == "# Guide\nmore\n"
    after = _files(repo.root)
    del after["docs/scratch-note.md"]
    after["docs/guide.md"] = b"# Guide\n"
    assert after == before


def test_target_runs_each_migration_once(
    repo: Repo, kiln_remote_sha: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    counts: dict[str, int] = {}
    for module in runner.MIGRATIONS:
        name = module.__name__
        counts[name] = 0

        def migrate(context: Any, name: str = name, real: Any = module.migrate) -> Any:
            counts[name] += 1
            return real(context)

        monkeypatch.setattr(module, "migrate", migrate)

    upgrade(target_ref=kiln_remote_sha)

    assert counts == dict.fromkeys(counts, 1)


@pytest.mark.parametrize("name", ["docs/index.md", ".editorconfig"])
def test_target_leaves_other_writers_unwritten_files_after_failed_validate(
    repo: Repo, kiln_remote_sha: str, name: str
) -> None:
    path = repo.root / name
    original = path.read_bytes()
    written = original + b"# another writer\n"

    def other_writer() -> None:
        assert path.read_bytes() == original  # the plan did not change it
        path.write_bytes(written)

    repo.before_validate = other_writer
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed") as failed:
        upgrade(target_ref=kiln_remote_sha)

    assert path.read_bytes() == written
    assert name in str(failed.value).partition("still changed: ")[2]


def test_target_restores_pin_files_and_lock_after_failed_validate(
    repo: Repo, kiln_remote_sha: str
) -> None:
    managed = repo.root / ".editorconfig"
    managed.unlink()
    state_path = repo.root / STATE
    state = DocumentUtils.read(state_path)
    del state["entries"][".editorconfig"]
    state_path.write_text(
        DocumentUtils.dumps(state, ConfigFormat.JSON), encoding="utf-8"
    )
    _commit(repo.root, "earlier baseline without editorconfig")
    ignored = repo.root / ".tmp/saved.txt"
    ignored.parent.mkdir(exist_ok=True)
    ignored.write_text("keep me", encoding="utf-8")
    assert git(repo.root, "status", "--porcelain", "--untracked-files=all") == ""
    before = _files(repo.root)

    def observe_writes() -> None:
        assert managed.is_file()
        assert (repo.root / LOCK).read_text(encoding="utf-8") == "new lock"

    repo.before_validate = observe_writes
    repo.update_lock = True
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed: task validate failed"):
        upgrade(target_ref=kiln_remote_sha)

    assert repo.task_calls == [
        ("task", "setup"),
        ("task", "format"),
        ("task", "validate"),
        ("task", "setup"),
    ]
    assert _files(repo.root) == before
    assert not managed.exists()
    assert ignored.read_text(encoding="utf-8") == "keep me"


def _commit_old_python_version(root: Path) -> None:
    (root / ".python-version").write_text("3.13\n", encoding="utf-8")
    _commit(root, "old python version")


def test_target_raises_an_old_python_version_before_the_gate(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _commit_old_python_version(repo.root)
    capsys.readouterr()

    def observe_writes() -> None:
        assert (repo.root / ".python-version").read_bytes() == b"3.14\n"
        assert ("task", "setup") in repo.task_calls

    repo.before_validate = observe_writes
    upgrade(target_ref=kiln_remote_sha)

    captured = capsys.readouterr()
    assert "3.13 → 3.14" in " ".join((captured.out + captured.err).split())


def test_target_restores_an_old_python_version_after_failed_validate(
    repo: Repo, kiln_remote_sha: str
) -> None:
    _commit_old_python_version(repo.root)
    before = _files(repo.root)

    def observe_writes() -> None:
        assert (repo.root / ".python-version").read_bytes() == b"3.14\n"
        assert (repo.root / LOCK).read_text(encoding="utf-8") == "new lock"

    repo.before_validate = observe_writes
    repo.update_lock = True
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed: task validate failed"):
        upgrade(target_ref=kiln_remote_sha)

    assert _files(repo.root) == before


def _commit_files(root: Path, *names: str) -> None:
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("committed\n", encoding="utf-8")
    _commit(root, "fixture files")


def _edit(root: Path, *names: str) -> None:
    for name in names:
        with (root / name).open("a", encoding="utf-8") as handle:
            handle.write("edited\n")


def _fail_gate_after(repo: Repo, ref: str, write: Callable[[], object]) -> str:
    repo.before_validate = lambda: (write(), None)[1]
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed") as failed:
        upgrade(target_ref=ref)
    return str(failed.value)


def _restore_command(output_text: str) -> str:
    (command,) = [
        line
        for line in output_text.splitlines()
        if line.startswith("git --literal-pathspecs restore")
    ]
    return command


def _run_in_shell(root: Path, command: str) -> None:
    subprocess.run(command, shell=True, cwd=root, check=True)


def test_failed_upgrade_lists_tracked_and_untracked_paths_apart(
    repo: Repo, kiln_remote_sha: str
) -> None:
    def write() -> None:
        _edit(repo.root, "README.md")
        (repo.root / "notes.txt").write_text("note\n", encoding="utf-8")

    message = _fail_gate_after(repo, kiln_remote_sha, write)

    changed, _, untracked = message.partition("still changed: ")[2].partition(
        "; still untracked: "
    )
    assert "README.md" in changed
    assert "notes.txt" not in changed
    assert "notes.txt" in untracked


def test_failed_upgrade_restore_command_clears_the_tree(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    names = [f"docs/a-rather-long-file-name-number-{n}.md" for n in range(3)]
    _commit_files(repo.root, *names)
    capsys.readouterr()

    _fail_gate_after(
        repo, kiln_remote_sha, lambda: _edit(repo.root, "README.md", *names)
    )

    command = _restore_command(capsys.readouterr().out)
    assert len(command) > 80
    _run_in_shell(repo.root, command)
    assert git(repo.root, "status", "--porcelain", "--untracked-files=all") == ""
    repo.before_validate = None
    upgrade(target_ref=kiln_remote_sha)
    assert repo.task_calls[-1] == ("task", "validate")


def test_failed_upgrade_names_a_path_with_a_space_and_a_renamed_file(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _commit_files(repo.root, "docs/a b.md", "docs/old.md")
    capsys.readouterr()

    def write() -> None:
        _edit(repo.root, "docs/a b.md")
        git(repo.root, "mv", "docs/old.md", "docs/new.md")

    message = _fail_gate_after(repo, kiln_remote_sha, write)

    changed = message.partition("still changed: ")[2]
    for name in ("docs/a b.md", "docs/old.md", "docs/new.md"):
        assert name in changed
    assert '"' not in changed
    assert "->" not in changed
    _run_in_shell(repo.root, _restore_command(capsys.readouterr().out))
    assert git(repo.root, "status", "--porcelain", "--untracked-files=all") == ""


def test_failed_upgrade_command_keeps_brackets(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _commit_files(repo.root, "docs/[draft].md")
    capsys.readouterr()

    _fail_gate_after(repo, kiln_remote_sha, lambda: _edit(repo.root, "docs/[draft].md"))

    assert "docs/[draft].md" in _restore_command(capsys.readouterr().out)


def test_failed_upgrade_that_left_nothing_changed_gives_no_advice(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed") as failed:
        upgrade(target_ref=kiln_remote_sha)

    for text in (str(failed.value), capsys.readouterr().out):
        assert "still " not in text
        assert "git --literal-pathspecs restore" not in text


def test_failed_upgrade_command_reverts_only_the_listed_paths(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _commit_files(repo.root, "docs/[d].md", "docs/d.md")
    capsys.readouterr()
    _fail_gate_after(repo, kiln_remote_sha, lambda: _edit(repo.root, "docs/[d].md"))
    command = _restore_command(capsys.readouterr().out)
    _edit(repo.root, "docs/d.md")

    _run_in_shell(repo.root, command)

    assert (repo.root / "docs/[d].md").read_text(encoding="utf-8") == "committed\n"
    assert (repo.root / "docs/d.md").read_text(encoding="utf-8") == (
        "committed\nedited\n"
    )


GATE: list[tuple[str | Path, ...]] = [
    ("task", "setup"),
    ("task", "format"),
    ("task", "validate"),
]


@pytest.mark.parametrize("force", [False, True])
@pytest.mark.parametrize("verb", ["setup", "format", "validate"])
def test_interrupted_gate_restores_and_raises_again(
    repo: Repo, kiln_remote_sha: str, verb: str, force: bool
) -> None:
    before = _files(repo.root)
    repo.update_lock = True
    repo.raises[("task", verb)] = KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        upgrade(target_ref=kiln_remote_sha, force=force)

    assert _files(repo.root) == before
    assert repo.task_calls == GATE[: GATE.index(("task", verb)) + 1]


def test_an_exception_in_the_gate_restores_and_raises_again(
    repo: Repo, kiln_remote_sha: str
) -> None:
    before = _files(repo.root)
    repo.update_lock = True
    error = OSError("boom")
    repo.raises[("task", "validate")] = error

    with pytest.raises(OSError) as raised:
        upgrade(target_ref=kiln_remote_sha)

    assert raised.value is error
    assert _files(repo.root) == before
    assert repo.task_calls == GATE


def test_interrupted_gate_says_how_to_bring_the_environment_back(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.raises[("task", "validate")] = KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        upgrade(target_ref=kiln_remote_sha)

    assert "run task setup" in " ".join(capsys.readouterr().err.split())


def test_interrupted_gate_names_what_is_still_changed(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _commit_files(repo.root, "docs/a.md")
    capsys.readouterr()
    repo.before_validate = lambda: _edit(repo.root, "docs/a.md")
    repo.raises[("task", "validate")] = KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        upgrade(target_ref=kiln_remote_sha)

    captured = capsys.readouterr()
    assert "docs/a.md" in captured.err
    assert "docs/a.md" in _restore_command(captured.out)


FLAT_EPIC = Path("docs/specs/epics/E3-flat")
RANGED_EPIC = Path("docs/specs/epics/E1-E10/E3-flat")


def _flat_epic(root: Path) -> None:
    (root / FLAT_EPIC).mkdir(parents=True)
    (root / FLAT_EPIC / "index.md").write_text(
        "# E3 — Flat\n\n|  |  |\n| -- | -- |\n| **State** | New |\n",
        encoding="utf-8",
    )
    (root / "docs/notes.md").write_text(
        "[E3](specs/epics/E3-flat/index.md)\n", encoding="utf-8"
    )
    _commit(root, "flat epic")


def test_target_moves_flat_epics_into_their_ranges(
    repo: Repo, kiln_remote_sha: str
) -> None:
    _flat_epic(repo.root)
    upgrade(target_ref=kiln_remote_sha)
    assert not (repo.root / FLAT_EPIC).exists()
    assert (repo.root / RANGED_EPIC / "index.md").is_file()
    assert (repo.root / "docs/notes.md").read_text(encoding="utf-8") == (
        "[E3](specs/epics/E1-E10/E3-flat/index.md)\n"
    )


def _comparable(name: str, content: bytes) -> object:
    """The file's content with what only upgrade's re-resolve changes removed."""
    if name == str(CONFIG_PATH):
        document = tomllib.loads(content.decode("utf-8"))
        document["kiln"].pop("ref", None)
        document["kiln"].pop("track", None)
        return document
    if name == "src/python_tool/cli.toml":
        # The re-resolve writes this section with different blank lines.
        return tomllib.loads(content.decode("utf-8"))
    if name == str(STATE_PATH):
        state = json.loads(content)
        # The config hash follows the dropped `track`; the `cli.toml` entry
        # hashes the bytes compared above.
        state["metadata"].pop("config_hash", None)
        state["entries"]["src/python_tool/cli.toml"].pop("content_hash", None)
        return state
    return content


def test_target_leaves_the_tree_apply_leaves(repo: Repo, kiln_remote_sha: str) -> None:
    upgrade(target_ref=kiln_remote_sha)
    _commit(repo.root, "re-resolved base")
    (repo.root / ".editorconfig").write_text("root = false\n", encoding="utf-8")
    cycle.apply(repo.root, force=[".editorconfig"])
    _flat_epic(repo.root)

    upgrade(target_ref=kiln_remote_sha)
    git(repo.root, "add", "-A")
    upgraded = _files(repo.root)
    assert (repo.root / RANGED_EPIC / "index.md").is_file()

    git(repo.root, "reset", "-q", "--hard")
    git(repo.root, "clean", "-qfd")
    upgrade(kiln_remote_sha, pin_only=True)
    apply()
    git(repo.root, "add", "-A")
    applied = _files(repo.root)
    assert (repo.root / RANGED_EPIC / "index.md").is_file()

    assert upgraded.keys() == applied.keys()
    for name, content in upgraded.items():
        assert _comparable(name, content) == _comparable(name, applied[name]), name


def test_target_restores_flat_epics_after_failed_validate(
    repo: Repo, kiln_remote_sha: str
) -> None:
    _flat_epic(repo.root)
    script = repo.root / FLAT_EPIC / "step.sh"
    script.write_text("#!/bin/sh\n", encoding="utf-8")
    script.chmod(0o755)
    _commit(repo.root, "epic script")
    before = _files(repo.root)
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed: task validate failed"):
        upgrade(target_ref=kiln_remote_sha)
    assert _files(repo.root) == before
    assert not (repo.root / RANGED_EPIC).exists()
    assert script.stat().st_mode & 0o777 == 0o755


def test_target_runs_every_verb_with_the_prune_skipped(
    repo: Repo, kiln_remote_sha: str
) -> None:
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.failed: task validate failed"):
        upgrade(target_ref=kiln_remote_sha)
    assert len(repo.task_envs) == len(repo.task_calls)
    assert repo.task_calls[-1] == ("task", "setup")
    assert all(e == {**os.environ, "KILN_SKIP_PRUNE": "1"} for e in repo.task_envs)


def test_target_skips_validate_and_restores_after_failed_setup(
    repo: Repo, kiln_remote_sha: str
) -> None:
    before = _files(repo.root)
    repo.update_lock = True
    repo.exit_codes[("task", "setup")] = [1, 0]
    with pytest.raises(AppException, match="upgrade.failed: task setup failed"):
        upgrade(target_ref=kiln_remote_sha)
    assert repo.task_calls == [("task", "setup"), ("task", "setup")]
    assert _files(repo.root) == before


def test_target_skips_validate_and_restores_after_failed_format(
    repo: Repo, kiln_remote_sha: str
) -> None:
    before = _files(repo.root)
    repo.exit_codes[("task", "format")] = [1]
    with pytest.raises(AppException, match="upgrade.failed: task format failed"):
        upgrade(target_ref=kiln_remote_sha)
    assert repo.task_calls == [
        ("task", "setup"),
        ("task", "format"),
        ("task", "setup"),
    ]
    assert _files(repo.root) == before


def test_target_reports_a_failed_recovery_setup(
    repo: Repo, kiln_remote_sha: str
) -> None:
    repo.exit_codes[("task", "setup")] = [0, 1]
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="recovery task setup also failed"):
        upgrade(target_ref=kiln_remote_sha)


def test_force_keeps_an_applied_upgrade_that_fails_validation(
    repo: Repo, kiln_remote_sha: str
) -> None:
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match="upgrade.kept: task validate failed"):
        upgrade(target_ref=kiln_remote_sha, force=True)
    assert repo.ref == kiln_remote_sha
    assert repo.dependencies == [OLD_RANGE]
    assert repo.task_calls == [
        ("task", "setup"),
        ("task", "format"),
        ("task", "validate"),
    ]


def test_force_does_not_keep_a_failed_apply(
    repo: Repo, kiln_remote_sha: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = _files(repo.root)

    def fail(root: Path, keep: frozenset[str] = frozenset()) -> None:
        assert (root / STATE).read_bytes() != before[str(STATE)]
        raise AppException("ownership checks failed")

    monkeypatch.setattr(output, "fail_on_errors", fail)
    with pytest.raises(AppException, match="ownership checks failed"):
        upgrade(target_ref=kiln_remote_sha, force=True)
    assert _files(repo.root) == before
    assert repo.task_calls == []


def test_cli_runs_upgrade(repo: Repo, kiln_remote_sha: str) -> None:
    assert app(["upgrade", kiln_remote_sha]) == 0
    assert repo.calls == [_dispatch(kiln_remote_sha)]


def test_the_launcher_runs_repo_upgrade(repo: Repo, kiln_remote_sha: str) -> None:
    _set_track(repo.root)
    upgrade(force=True)
    (command,) = repo.calls
    assert command[3:] == (
        "kiln",
        "repo-upgrade",
        "--target-ref",
        kiln_remote_sha,
        "--target-track",
        "feature/v1",
        "--force",
    )


def test_the_hidden_repo_upgrade_runs_the_target_path(
    repo: Repo, kiln_remote_sha: str
) -> None:
    assert app(["repo-upgrade", "--target-ref", kiln_remote_sha]) == 0
    assert repo.ref == kiln_remote_sha
    assert repo.task_calls == [
        ("task", "setup"),
        ("task", "format"),
        ("task", "validate"),
    ]


def _last_json(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def _assert_apply_is_clean(capsys: pytest.CaptureFixture[str]) -> None:
    apply(dry_run=True, json=True)
    payload = _last_json(capsys)
    assert all(row["action"] in ("unchanged", "skip") for row in payload["artifacts"])


def test_target_migrates_an_older_schema(sparse: Repo, kiln_remote_sha: str) -> None:
    path = sparse.root / CONFIG_PATH
    text = path.read_text(encoding="utf-8")
    assert "schema_version = 1" in text
    path.write_text(
        text.replace("schema_version = 1", "schema_version = 0"), encoding="utf-8"
    )
    _commit(sparse.root, "older schema")
    upgrade(target_ref=kiln_remote_sha)
    assert "schema_version = 1" in path.read_text(encoding="utf-8")


def test_target_writes_the_commented_form(sparse: Repo, kiln_remote_sha: str) -> None:
    upgrade(target_ref=kiln_remote_sha)
    text = (sparse.root / CONFIG_PATH).read_text(encoding="utf-8")
    assert '# One of: "default-branch", "every-run".' in text


def test_target_keeps_a_hand_set_key_then_apply_dry_run_is_clean(
    sparse: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = sparse.root / CONFIG_PATH
    path.write_text(
        path.read_text(encoding="utf-8").replace("sonar = false", "sonar = true"),
        encoding="utf-8",
    )
    _commit(sparse.root, "hand edit")
    upgrade(target_ref=kiln_remote_sha)
    assert "sonar = true" in path.read_text(encoding="utf-8")
    _assert_apply_is_clean(capsys)


def test_target_keeps_the_active_keys(sparse: Repo, kiln_remote_sha: str) -> None:
    before = set_paths(load_config(sparse.root).document)
    upgrade(target_ref=kiln_remote_sha)
    after = set_paths(load_config(sparse.root).document)
    pin = {"kiln.ref", "kiln.track"}
    assert after - pin == before - pin


def test_target_takes_a_changed_default_for_a_commented_key(
    sparse: Repo, kiln_remote_sha: str, changed_site_dir: str
) -> None:
    upgrade(target_ref=kiln_remote_sha)
    text = (sparse.root / CONFIG_PATH).read_text(encoding="utf-8")
    assert f'# site_dir = "{changed_site_dir}"' in text
    assert not any(line.startswith("site_dir") for line in text.splitlines())


def _seed_backups(root: Path) -> list[Path]:
    seeded = [root / BACKUPS / f"200001{day:02d}T000000Z" for day in range(1, 13)]
    for folder in seeded:
        folder.mkdir(parents=True)
    return seeded


def test_a_passing_upgrade_prunes_the_backups(repo: Repo, kiln_remote_sha: str) -> None:
    _seed_backups(repo.root)
    upgrade(target_ref=kiln_remote_sha)
    assert sum(path.is_dir() for path in (repo.root / BACKUPS).iterdir()) == 10


@pytest.mark.parametrize(
    ("force", "message"), [(False, "upgrade.failed"), (True, "upgrade.kept")]
)
def test_a_failed_gate_prunes_no_backup(
    repo: Repo, kiln_remote_sha: str, force: bool, message: str
) -> None:
    seeded = _seed_backups(repo.root)
    repo.exit_codes[("task", "validate")] = [1]
    with pytest.raises(AppException, match=message):
        upgrade(target_ref=kiln_remote_sha, force=force)
    assert all(folder.is_dir() for folder in seeded)


def test_a_stopped_upgrade_prints_bracketed_paths_as_they_are(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.before_validate = lambda: (
        (repo.root / "a[b]c.txt").write_text("note\n", encoding="utf-8"),
        None,
    )[1]
    repo.raises[("task", "validate")] = KeyboardInterrupt()
    capsys.readouterr()

    with pytest.raises(KeyboardInterrupt):
        upgrade(target_ref=kiln_remote_sha)

    warning = capsys.readouterr().err
    assert "a[b]c.txt" in warning
    assert "\\" not in warning


def _json_dispatch(ref: str, command: str) -> tuple[str, ...]:
    return (*_dispatch(ref)[:4], "--json", command)


@pytest.mark.parametrize("command", ["repo-upgrade", "pin_and_apply"])
def test_json_is_passed_to_the_other_kiln(
    repo: Repo, kiln_remote_sha: str, command: str
) -> None:
    if command == "pin_and_apply":
        options, expected = (
            ["--pin-and-apply"],
            _json_dispatch(kiln_remote_sha, "apply"),
        )
    else:
        options, expected = (
            [],
            (
                *_json_dispatch(kiln_remote_sha, command),
                "--target-ref",
                kiln_remote_sha,
            ),
        )

    assert app(["--json", "upgrade", kiln_remote_sha, *options]) == 0

    assert repo.calls == [expected]


@pytest.mark.parametrize("mode", [OutputMode.JSON, OutputMode.PLAIN])
def test_a_json_upgrade_keeps_the_checks_off_standard_output(
    repo: Repo, kiln_remote_sha: str, mode: OutputMode
) -> None:
    console.set_mode(mode)

    upgrade(target_ref=kiln_remote_sha)

    assert repo.redirects == [mode is OutputMode.JSON] * 3


def test_a_failed_json_upgrade_says_why(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.exit_codes[("task", "validate")] = [1]
    capsys.readouterr()

    code = app(["--json", "repo-upgrade", "--target-ref", kiln_remote_sha])

    captured = capsys.readouterr()
    assert code == 1
    assert isinstance(json.loads(captured.out), dict)
    assert "upgrade.failed" in captured.err


def test_a_refused_json_upgrade_says_why(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo.root / "untracked.txt").write_text("keep me", encoding="utf-8")
    capsys.readouterr()

    code = app(["--json", "repo-upgrade", "--target-ref", kiln_remote_sha])

    captured = capsys.readouterr()
    assert code == 1
    assert "upgrade.dirty" in captured.err
    assert captured.out == ""


def test_a_json_restore_command_is_not_on_standard_output(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    console.set_mode(OutputMode.JSON)

    _fail_gate_after(repo, kiln_remote_sha, lambda: _edit(repo.root, "README.md"))

    captured = capsys.readouterr()
    assert isinstance(json.loads(captured.out), dict)
    assert "README.md" in _restore_command(captured.err)


def test_a_json_failure_names_a_bracketed_path_as_it_is(
    repo: Repo, kiln_remote_sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _commit_files(repo.root, "docs/[draft].md")
    console.set_mode(OutputMode.JSON)

    message = _fail_gate_after(
        repo, kiln_remote_sha, lambda: _edit(repo.root, "docs/[draft].md")
    )

    assert "still changed: docs/[draft].md" in message
