"""`kiln configure` asks each config key, previews the change and applies it."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console
from tests.conftest import snapshot

from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH
from rn_forge.kiln.commands.configure import configure
from rn_forge.kiln.commands.doctor import doctor
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.core import kiln_ref

WRITE = "Write config.toml and apply?"


class Terminal:
    """Answers each prompt by its question, else with the default, recording the asks."""

    def __init__(self, answers: dict[str, str], write: bool) -> None:
        self.answers = answers
        self.write = write
        self.questions: list[str] = []

    def prompt(self, msg: str, *, default: str | None = None, **_: Any) -> str:
        self.questions.append(msg)
        return self.answers.get(msg) or default or ""

    def confirm(self, msg: str, *, default: bool = False) -> bool:
        self.questions.append(msg)
        return self.write if msg == WRITE else default


def _terminal(
    monkeypatch: pytest.MonkeyPatch,
    answers: dict[str, str] | None = None,
    *,
    write: bool = True,
    tty: bool = True,
) -> Terminal:
    terminal = Terminal(answers or {}, write)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: tty)
    monkeypatch.setattr(console, "prompt", terminal.prompt)
    monkeypatch.setattr(console, "confirm", terminal.confirm)
    return terminal


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, rendered_copy: Callable[..., Path]) -> Path:
    """A copy of the rendered `python-tool` repo, applied once more."""
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def test_configure_changes_one_key_and_applies(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch, {"ci.doctor_full": "default-branch"})

    configure()

    assert '\ndoctor_full = "default-branch"' in (repo / CONFIG_PATH).read_text("utf-8")
    doctor([repo], full=True)


def test_configure_sets_the_description(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch, {"repository.description": "One line."})

    configure("repository")

    assert '\ndescription = "One line."' in (repo / CONFIG_PATH).read_text("utf-8")
    assert "\nsite_description: One line.\n" in (repo / "mkdocs.yml").read_text("utf-8")


def test_configure_keeps_every_default_on_enter(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal = _terminal(monkeypatch)
    before = snapshot(repo)

    configure()

    assert terminal.questions
    assert WRITE not in terminal.questions
    assert "no change" in capsys.readouterr().out
    assert snapshot(repo) == before


def test_configure_limits_to_a_prefix(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch)

    configure("ci")

    assert terminal.questions
    assert all(question.startswith("ci.") for question in terminal.questions)


def test_configure_skips_keys_kiln_writes(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch)

    configure()

    asked = set(terminal.questions)
    assert {"schema_version", "repository.name", "archetype"}.isdisjoint(asked)
    assert not [q for q in asked if q.startswith(("kiln.", "source.", "cli"))]
    assert not [q for q in asked if "[]" in q]
    assert {"ci", "docs", "tasks", "repository"}.isdisjoint(asked)


def test_configure_declined_writes_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch, {"ci.doctor_full": "default-branch"}, write=False)
    before = snapshot(repo)

    configure()

    assert snapshot(repo) == before


def test_configure_refuses_an_invalid_answer_by_key(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch, {"ci.release": "pypi"})
    before = snapshot(repo)

    with pytest.raises(AppException, match=r"ci\.release"):
        configure()

    assert snapshot(repo) == before


def test_configure_needs_a_terminal(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch, tty=False)

    with pytest.raises(AppException, match=r"configure\.needs-terminal"):
        configure()


def test_configure_outside_a_repository_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch)
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.chdir(outside)

    with pytest.raises(AppException):
        configure()


def test_configure_refuses_when_the_config_pins_another_kiln(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_install: Callable[..., Path],
    kiln_remote_sha: str,
) -> None:
    fake_install()
    kiln_ref.write_pin(repo / CONFIG_PATH, kiln_remote_sha, None)
    terminal = _terminal(monkeypatch)
    before = snapshot(repo)

    with pytest.raises(AppException) as raised:
        configure()

    assert "kiln.pin-mismatch" in str(raised.value)
    assert f"task kiln:pin -- {kiln_remote_sha}" in str(raised.value)
    assert terminal.questions == []
    assert snapshot(repo) == before
