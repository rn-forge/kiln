"""`kiln upgrade --pin-only` and `--pin-and-apply`: move a repository's `[kiln] ref`."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.commands.upgrade import upgrade
from rn_forge.kiln.main import app
from rn_forge.kiln.modules.core import kiln_ref, process
from rn_forge.kiln.composition import cycle

from tests.conftest import git, write_config
from rn_forge.kiln.constants import KILN_GIT, ArchetypeName, CONFIG_PATH
from rn_forge.kiln.composition.manager import load as load_config

CONFIG = Path(CONFIG_PATH.as_posix())


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    console.set_mode(OutputMode.PLAIN)
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def _files(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_writes_only_the_ref(
    repo: Path, capsys: pytest.CaptureFixture[str], kiln_remote_sha: str
) -> None:
    kiln_ref.write_pin(repo / CONFIG, "v0.0.1", None)
    before = _files(repo)
    upgrade(kiln_remote_sha, pin_only=True)
    after = _files(repo)
    assert {k for k in after if after[k] != before.get(k)} == {str(CONFIG)}
    assert set(after) == set(before)
    old = before[str(CONFIG)].decode()
    new = after[str(CONFIG)].decode()
    assert old.replace('ref = "v0.0.1"', f'ref = "{kiln_remote_sha}"') == new
    assert f"kiln ref v0.0.1 \u2192 {kiln_remote_sha}" in capsys.readouterr().out


def test_the_cli_takes_the_ref_as_an_argument(repo: Path, kiln_remote_sha: str) -> None:
    assert app(["upgrade", "--pin-only", kiln_remote_sha]) == 0
    assert (
        tomllib.loads((repo / CONFIG).read_text(encoding="utf-8"))["kiln"]["ref"]
        == kiln_remote_sha
    )


@pytest.mark.parametrize("ref", ["", "   "])
def test_a_blank_ref_is_refused_and_writes_nothing(repo: Path, ref: str) -> None:
    kiln_ref.write_pin(repo / CONFIG, "v0.0.1", None)
    before = _files(repo)
    with pytest.raises(AppException):
        upgrade(ref, pin_only=True)
    assert _files(repo) == before


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    write_config(tmp_path)
    monkeypatch.chdir(tmp_path)
    yield tmp_path
    console.set_mode(OutputMode.PLAIN)


def _kiln(root: Path) -> dict:
    return tomllib.loads((root / CONFIG).read_text(encoding="utf-8")).get("kiln", {})


def test_a_branch_pins_its_newest_commit(root: Path, kiln_remote_sha: str) -> None:
    upgrade("feature/v1", pin_only=True)
    assert _kiln(root) == {"ref": kiln_remote_sha, "track": "feature/v1"}


def test_a_sha_drops_track(root: Path) -> None:
    upgrade("feature/v1", pin_only=True)
    upgrade("a" * 40, pin_only=True)
    assert _kiln(root) == {"ref": "a" * 40}


def test_pin_only_without_a_ref_follows_track(
    root: Path,
    kiln_remote: tuple[str, str],
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A private copy, so the shared remote's `feature/v1` does not move.
    base = tmp_path_factory.mktemp("moving-remote")
    bare = base / "kiln.git"
    git(base, "clone", "-q", "--bare", kiln_remote[0], str(bare))
    work = base / "work"
    git(base, "clone", "-q", str(bare), str(work))
    monkeypatch.setattr(kiln_ref, "REMOTE", bare.as_uri())
    upgrade("feature/v1", pin_only=True)
    assert _kiln(root)["ref"] == kiln_remote[1]
    git(work, "commit", "-q", "--allow-empty", "-m", "next")
    git(work, "push", "-q", "origin", "feature/v1")
    new = git(work, "rev-parse", "HEAD")
    upgrade(pin_only=True)
    assert _kiln(root) == {"ref": new, "track": "feature/v1"}


def test_a_tag_pins_its_commit_and_is_tracked(root: Path, kiln_remote_sha: str) -> None:
    upgrade("v0.0.1", pin_only=True)
    assert _kiln(root) == {"ref": kiln_remote_sha, "track": "v0.0.1"}


def test_an_annotated_tag_pins_the_commit_it_points_at(
    root: Path,
    kiln_remote: tuple[str, str],
    kiln_remote_sha: str,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = tmp_path_factory.mktemp("annotated-remote")
    bare = base / "kiln.git"
    git(base, "clone", "-q", "--bare", kiln_remote[0], str(bare))
    git(bare, "tag", "-a", "v0.0.2", "-m", "release", kiln_remote_sha)
    monkeypatch.setattr(kiln_ref, "REMOTE", bare.as_uri())
    upgrade("v0.0.2", pin_only=True)
    assert _kiln(root) == {"ref": kiln_remote_sha, "track": "v0.0.2"}


def test_a_missing_release_tag_is_not_taken_from_a_branch(
    root: Path,
    kiln_remote: tuple[str, str],
    kiln_remote_sha: str,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = tmp_path_factory.mktemp("branch-remote")
    bare = base / "kiln.git"
    git(base, "clone", "-q", "--bare", kiln_remote[0], str(bare))
    git(bare, "branch", "v0.0.3", kiln_remote_sha)
    monkeypatch.setattr(kiln_ref, "REMOTE", bare.as_uri())
    with pytest.raises(AppException, match="kiln.ref-unknown"):
        upgrade("v0.0.3", pin_only=True)


@pytest.mark.parametrize("ref", ["", "no-such-branch", "v9.9.9"])
def test_errors_write_nothing(root: Path, ref: str) -> None:
    before = (root / CONFIG).read_bytes()
    with pytest.raises(AppException):
        upgrade(ref, pin_only=True)
    assert (root / CONFIG).read_bytes() == before


def test_a_branch_ref_repository_migrates(root: Path, kiln_remote_sha: str) -> None:
    path = root / CONFIG
    path.write_text(path.read_text() + '\n[kiln]\nref = "feature/v1"\n')
    with pytest.raises(AppException):
        load_config(root)
    upgrade("feature/v1", pin_only=True)
    assert _kiln(root) == {"ref": kiln_remote_sha, "track": "feature/v1"}
    load_config(root)


def test_show_prints_the_ref(
    root: Path, capsys: pytest.CaptureFixture[str], kiln_remote_sha: str
) -> None:
    upgrade("feature/v1", pin_only=True)
    before = (root / CONFIG).read_bytes()
    capsys.readouterr()
    upgrade(show=True)
    assert capsys.readouterr().out.strip() == kiln_remote_sha
    assert (root / CONFIG).read_bytes() == before


@pytest.mark.parametrize(
    "options", [{"ref": "main"}, {"pin_only": True}, {"force": True}]
)
def test_show_stands_alone(root: Path, options: dict[str, object]) -> None:
    before = (root / CONFIG).read_bytes()
    with pytest.raises(AppException, match="upgrade.show-alone"):
        upgrade(show=True, **options)
    assert (root / CONFIG).read_bytes() == before


class _Apply:
    """A fake `process.run` that records the `uvx` command and fakes its exit."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.commands: list[tuple[str, ...]] = []
        self.return_code = 0
        self.error: BaseException | None = None
        self._real = process.run
        monkeypatch.setattr(process, "run", self._run)

    def _run(self, label: str, *args: str, **kwargs: Any) -> Any:
        if args[0] != "uvx":
            return self._real(label, *args, **kwargs)
        self.commands.append(args)
        if self.error:
            raise self.error
        return SimpleNamespace(return_code=self.return_code)


@pytest.fixture
def applied(monkeypatch: pytest.MonkeyPatch) -> _Apply:
    return _Apply(monkeypatch)


def _edited_config(root: Path, table: str) -> bytes:
    """Commit the config with *table*, edit it, and return the edited bytes."""
    path = root / CONFIG
    path.write_text(path.read_text(encoding="utf-8") + table, encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", str(CONFIG))
    git(root, "commit", "-q", "-m", "initial")
    path.write_text(path.read_text(encoding="utf-8") + "# my note\n", encoding="utf-8")
    return path.read_bytes()


@pytest.mark.parametrize(
    "table",
    [
        f'\n[kiln]\nref = "{"b" * 40}"  # held\ntrack = "main"\n',
        f'\n[kiln]\nref = "{"b" * 40}"  # held\n',
        "",
    ],
    ids=["tracked", "untracked", "no-table"],
)
def test_a_failed_apply_puts_the_pin_back(
    root: Path, applied: _Apply, table: str
) -> None:
    before = _edited_config(root, table)
    applied.return_code = 3
    with pytest.raises(AppException, match="upgrade.pin-failed.*exited 3"):
        upgrade("feature/v1", pin_and_apply=True)
    assert len(applied.commands) == 1
    assert (root / CONFIG).read_bytes() == before


def test_an_interrupted_apply_puts_the_pin_back(root: Path, applied: _Apply) -> None:
    before = _edited_config(root, "")
    applied.error = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        upgrade("feature/v1", pin_and_apply=True)
    assert (root / CONFIG).read_bytes() == before


def test_a_successful_apply_keeps_the_new_pin(
    root: Path, applied: _Apply, kiln_remote_sha: str
) -> None:
    upgrade("feature/v1", pin_and_apply=True)
    assert _kiln(root) == {"ref": kiln_remote_sha, "track": "feature/v1"}
    assert applied.commands == [
        (
            "uvx",
            "--from",
            f"rn-forge-kiln @ {KILN_GIT}@{kiln_remote_sha}",
            "kiln",
            "apply",
        )
    ]


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"show": True}, "upgrade.show-alone"),
        ({"pin_only": True}, "upgrade.pin-and-apply-alone"),
        ({"force": True}, "upgrade.pin-and-apply-alone"),
    ],
)
def test_pin_and_apply_stands_alone(
    root: Path, applied: _Apply, options: dict[str, bool], code: str
) -> None:
    before = (root / CONFIG).read_bytes()
    with pytest.raises(AppException, match=code):
        upgrade(pin_and_apply=True, **options)
    assert applied.commands == []
    assert (root / CONFIG).read_bytes() == before


def test_a_ref_that_does_not_exist_starts_no_apply(root: Path, applied: _Apply) -> None:
    before = (root / CONFIG).read_bytes()
    with pytest.raises(AppException, match="kiln.ref-unknown"):
        upgrade("no-such-branch", pin_and_apply=True)
    assert applied.commands == []
    assert (root / CONFIG).read_bytes() == before
