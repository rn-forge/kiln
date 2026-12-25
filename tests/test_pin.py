"""`kiln upgrade --pin-only`: move a repository's `[kiln] ref`, and nothing else."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.commands.upgrade import upgrade
from rn_forge.kiln.main import app
from rn_forge.kiln.modules.core import kiln_ref
from rn_forge.kiln.composition import cycle

from tests.conftest import git, write_config
from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH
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
