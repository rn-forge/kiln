"""An archetype with no adopter is created only with `--allow-untested`."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.commands.upgrade import upgrade
from rn_forge.kiln.constants import ArchetypeName

from tests.commands.test_new_asks import _terminal
from tests.commands.test_upgrade import _commit, _install_fakes
from tests.conftest import git, new_repo

UNTESTED = ArchetypeName.PYTHON_WEB_API


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _plain_console() -> Iterator[None]:
    yield
    console.set_mode(OutputMode.PLAIN)


def test_new_refuses_an_untested_archetype(tmp_path: Path) -> None:
    with pytest.raises(AppException, match="--allow-untested") as refused:
        new_repo(tmp_path / "demo", archetype=UNTESTED)
    assert f"--archetype={UNTESTED}" in str(refused.value)
    assert not (tmp_path / "demo").exists()


def test_new_creates_an_untested_archetype_when_allowed(tmp_path: Path) -> None:
    new_repo(tmp_path / "demo", archetype=UNTESTED, allow_untested=True, yes=True)
    assert (tmp_path / "demo" / ".rn-forge" / "kiln" / "config.toml").is_file()


@pytest.mark.parametrize("allowed", [False, True])
def test_the_menu_offers_an_untested_archetype_only_when_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allowed: bool
) -> None:
    terminal = _terminal(
        monkeypatch, [""], [False], selects=[ArchetypeName.PYTHON_TOOL]
    )
    new_repo(tmp_path / "demo", allow_untested=allowed)
    offered = [choice.value for choice in terminal.choices["Archetype"]]
    assert (UNTESTED in offered) is allowed
    assert ArchetypeName.PYTHON_WEB_APP in offered


@pytest.mark.docs
def test_the_catalogue_marks_the_archetype_untested() -> None:
    standard = Path(__file__).parents[2] / "docs" / "reference" / "standard-repo.md"
    (row,) = [
        line
        for line in standard.read_text(encoding="utf-8").splitlines()
        if line.startswith(f"| `{UNTESTED}` |")
    ]
    assert "`untested`" in row


def test_an_existing_repository_applies_and_upgrades(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
    kiln_remote_sha: str,
) -> None:
    root = rendered_copy(UNTESTED)
    monkeypatch.chdir(root)
    upgrade("a" * 40, pin_only=True)
    apply()
    git(root, "init", "-q")
    _commit(root, "base")
    repo = _install_fakes(root, monkeypatch)

    upgrade(target_ref=kiln_remote_sha)

    assert repo.ref == kiln_remote_sha
    assert repo.task_calls == [
        ("task", "setup"),
        ("task", "format"),
        ("task", "validate"),
    ]
