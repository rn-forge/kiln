"""`kiln new` asks for a missing value on a terminal."""

from __future__ import annotations
import pytest
import sys
import tomllib
from pathlib import Path
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import Choice, OutputMode, console
from rn_forge.kiln import archetypes, commands
from collections.abc import Sequence
from typing import Any


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`kiln new` stages beneath the current directory; keep that out of the repo."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _reset_console_mode() -> Any:
    yield
    console.set_mode(OutputMode.PLAIN)


class Terminal:
    """Answers `console.prompt`, `select` and `confirm` from queues, recording each ask."""

    def __init__(
        self,
        answers: list[str],
        confirms: list[bool] | None = None,
        selects: list[str] | None = None,
    ) -> None:
        self.answers = answers
        self.confirms = confirms or []
        self.selects = selects or []
        self.questions: list[str] = []
        self.confirmed: list[str] = []
        self.choices: dict[str, Sequence[Choice]] = {}
        self.defaults: dict[str, str | None] = {}
        self.rows: list[Any] = []
        self.events: list[str] = []

    def prompt(self, msg: str, *, default: str | None = None, **_: Any) -> str:
        self.questions.append(msg)
        answer = self.answers.pop(0)
        return answer or default or ""

    def select(
        self, msg: str, choices: Sequence[Choice], *, default: str | None = None
    ) -> str:
        self.questions.append(msg)
        self.choices[msg] = choices
        self.defaults[msg] = default
        if self.selects:
            return self.selects.pop(0)
        return default or choices[0].value

    def table(self, *columns: str, rows: Any, **_: Any) -> None:
        self.events.append("table")
        self.rows = [tuple(row) for row in rows]

    def confirm(self, msg: str, *, default: bool = False) -> bool:
        self.events.append("confirm")
        self.confirmed.append(msg)
        return self.confirms.pop(0)


def _terminal(
    monkeypatch: pytest.MonkeyPatch,
    answers: list[str],
    confirms: list[bool] | None = None,
    *,
    selects: list[str] | None = None,
    tty: bool = True,
) -> Terminal:
    terminal = Terminal(answers, confirms, selects)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: tty)
    monkeypatch.setattr(console, "prompt", terminal.prompt)
    monkeypatch.setattr(console, "select", terminal.select)
    monkeypatch.setattr(console, "table", terminal.table)
    monkeypatch.setattr(console, "confirm", terminal.confirm)
    return terminal


def _config(directory: Path) -> dict[str, Any]:
    text = (directory / ".rn-forge/kiln/config.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def test_new_asks_for_a_missing_archetype_and_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(
        monkeypatch, ["acme", ""], [True], selects=["python-tool", "mkdocs"]
    )
    asked = tmp_path / "asked" / "demo"
    asked.parent.mkdir()
    commands.new(asked)

    flagged = tmp_path / "flagged" / "demo"
    flagged.parent.mkdir()
    monkeypatch.chdir(flagged.parent)
    commands.new(
        flagged,
        archetype="python-tool",
        owner="acme",
        docs="mkdocs",
        module="demo",
        yes=True,
    )

    assert terminal.questions == [
        "Archetype",
        "GitHub owner",
        "Docs profile",
        "Import module",
    ]
    assert terminal.confirmed == [f"Create {asked}?"]
    assert _config(asked) == _config(flagged)


def test_new_asks_nothing_a_flag_gave(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch, [""], [False])

    commands.new(tmp_path / "demo", archetype="python-tool", owner="acme")

    assert terminal.questions == ["Docs profile", "Import module"]


def test_new_asks_backend_only_where_the_archetype_has_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    web = _terminal(monkeypatch, [""], [False])
    commands.new(tmp_path / "web", archetype="python-web-app", owner="acme")
    assert "Backend" in web.questions
    assert "Frontend" in web.questions

    tool = _terminal(monkeypatch, [""], [False])
    commands.new(tmp_path / "tool", archetype="python-tool", owner="acme")
    assert "Backend" not in tool.questions
    assert "Frontend" not in tool.questions


def test_new_hides_untested_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hidden = _terminal(monkeypatch, [""], [False])
    commands.new(tmp_path / "hidden", archetype="python-web-app", owner="acme")
    offered = [c.value for key in ("Backend", "Frontend") for c in hidden.choices[key]]
    assert "django" not in offered
    assert "react" not in offered

    shown = _terminal(monkeypatch, [""], [False])
    commands.new(
        tmp_path / "shown",
        archetype="python-web-app",
        owner="acme",
        allow_untested=True,
    )
    offered = [c.value for key in ("Backend", "Frontend") for c in shown.choices[key]]
    assert "django" in offered
    assert "react" in offered


def test_new_declined_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch, [""], [False])
    directory = tmp_path / "demo"

    commands.new(directory, archetype="python-tool", owner="acme")

    assert not directory.exists()
    assert not (tmp_path / ".staging" / "demo").exists()


def test_new_dry_run_does_not_confirm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch, [""])

    commands.new(tmp_path / "demo", archetype="python-tool", owner="acme", dry_run=True)

    assert terminal.questions == ["Docs profile", "Import module"]
    assert terminal.confirmed == []
    assert not (tmp_path / "demo").exists()


def test_new_without_a_terminal_still_requires_the_archetype(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch, [], tty=False)

    with pytest.raises(AppException) as raised:
        commands.new(tmp_path / "demo")

    assert "--archetype is required" in raised.value.message
    assert terminal.questions == []


@pytest.mark.parametrize("flag", ["yes", "json"])
def test_new_with_yes_or_json_never_asks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    terminal = _terminal(monkeypatch, [])

    with pytest.raises(AppException) as raised:
        commands.new(tmp_path / "demo", **{flag: True})
    assert "--archetype is required" in raised.value.message

    with pytest.raises(AppException) as owner:
        commands.new(tmp_path / "demo", archetype="python-tool", **{flag: True})
    assert owner.value.message.startswith("new.owner-required: ")

    assert terminal.questions == []


def test_new_asks_for_an_archetype_with_descriptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch, ["acme", ""], [False])

    commands.new(tmp_path / "demo")

    choices = terminal.choices["Archetype"]
    assert [c.value for c in choices] == list(archetypes.shipped())
    assert len(choices) == 6
    for choice in choices:
        assert choice.description
        assert choice.description == archetypes.load(choice.value).description


def test_new_asks_for_the_docs_profile_with_a_menu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch, [""], [False])

    commands.new(tmp_path / "demo", archetype="python-tool", owner="acme")

    assert terminal.defaults["Docs profile"] == "mkdocs"
    assert all(not c.description for c in terminal.choices["Docs profile"])
    assert "mkdocs" in [c.value for c in terminal.choices["Docs profile"]]


def test_new_prints_a_summary_before_it_confirms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch, ["acme", "demo_mod"], [False])
    terminal.selects.extend(["python-tool", "mkdocs"])

    commands.new(tmp_path / "demo")

    assert terminal.events == ["table", "confirm"]
    rows = dict(terminal.rows)
    assert rows["Archetype"] == "python-tool"
    assert rows["Owner"] == "acme"
    assert rows["Docs"] == "mkdocs"
    assert rows["Module"] == "demo_mod"
    assert "Backend" not in rows
    assert "Frontend" not in rows


def test_new_summary_omits_what_is_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "given.toml"
    config.write_text('[repository]\nowner = "acme"\n', encoding="utf-8")
    terminal = _terminal(monkeypatch, [""], [False])

    commands.new(tmp_path / "demo", archetype="python-tool", config=str(config))

    assert "table" in terminal.events
    assert "Owner" not in dict(terminal.rows)


@pytest.mark.parametrize("flag", ["yes", "dry_run"])
def test_new_prints_no_summary_with_yes_or_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    terminal = _terminal(monkeypatch, [""])

    commands.new(
        tmp_path / "demo",
        archetype="python-tool",
        owner="acme",
        module="demo",
        **{flag: True},
    )

    assert "table" not in terminal.events


def test_new_prints_next_steps_on_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _terminal(monkeypatch, [])
    directory = tmp_path / "demo"

    commands.new(
        directory, archetype="python-tool", owner="acme", module="demo", yes=True
    )

    out = "".join(capsys.readouterr().out.split())
    created = out.index(f"Created{directory}")
    cd = out.index(f"cd{directory}")
    setup = out.index("tasksetup")
    assert created < cd < setup


def test_new_prints_no_next_steps_with_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _terminal(monkeypatch, [])
    directory = tmp_path / "demo"

    commands.new(
        directory,
        archetype="python-tool",
        owner="acme",
        module="demo",
        yes=True,
        json=True,
    )

    assert f"cd{directory}" not in "".join(capsys.readouterr().out.split())
