"""`kiln apply` asks about each blocking change on a terminal."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln import commands
from rn_forge.kiln.modules.core import cycle

from tests.conftest import snapshot
from rn_forge.kiln.constants import ArchetypeName

DRIFTED = ("Taskfile.yml", ".editorconfig")


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    """A copy of the rendered `python-tool` repo with two drifted files."""
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    (root / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    cycle.apply(root)
    monkeypatch.chdir(root)
    for name in DRIFTED:
        path = root / name
        path.write_text(path.read_text(encoding="utf-8") + "\n# edit\n", "utf-8")
    yield root
    console.set_mode(OutputMode.PLAIN)


def _terminal(monkeypatch: pytest.MonkeyPatch, answers: list[str]) -> list[str]:
    """Make stdin a terminal and queue *answers*; return the questions asked."""
    asked: list[str] = []
    queue = iter(answers)

    def prompt(question: str, *args: Any, **kwargs: Any) -> str:
        asked.append(question)
        return next(queue)

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(console, "prompt", prompt)
    return asked


def _backups(root: Path) -> list[Path]:
    return [
        p for p in (root / ".rn-forge" / "kiln" / "backups").rglob("*") if p.is_file()
    ]


def test_apply_asks_on_a_terminal(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = _terminal(monkeypatch, ["y", "y"])

    commands.apply()

    assert len(asked) == 2
    for name in DRIFTED:
        assert "# edit" not in (repo / name).read_text(encoding="utf-8")
    backed_up = {p.name for p in _backups(repo)}
    assert {Path(name).name for name in DRIFTED} <= backed_up or len(backed_up) >= 2


def test_apply_keeps_a_declined_file(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _terminal(monkeypatch, ["y", "n"])
    # The questions follow plan order; find which file is declined.
    declined: list[str] = []
    real_prompt = console.prompt

    def prompt(question: str, *args: Any, **kwargs: Any) -> str:
        answer = real_prompt(question, *args, **kwargs)
        if answer == "n":
            declined.append(question)
        return answer

    monkeypatch.setattr(console, "prompt", prompt)

    commands.apply()

    assert len(declined) == 1
    kept = [name for name in DRIFTED if name in declined[0]]
    restored = [name for name in DRIFTED if name not in declined[0]]
    assert len(kept) == 1
    assert "# edit" in (repo / kept[0]).read_text(encoding="utf-8")
    assert "# edit" not in (repo / restored[0]).read_text(encoding="utf-8")
    monkeypatch.setattr(console, "prompt", real_prompt)
    capsys.readouterr()
    with pytest.raises(AppException, match=r"check\(s\) failed"):
        commands.doctor([repo])
    captured = capsys.readouterr()
    assert "drifted" in captured.out + captured.err


def test_apply_never_asks_without_a_terminal(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _terminal(monkeypatch, [])
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    before = snapshot(repo)

    with pytest.raises(AppException, match="Taskfile.yml"):
        commands.apply()

    assert asked == []
    assert snapshot(repo) == before


def test_apply_never_asks_for_json_or_dry_run(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _terminal(monkeypatch, [])
    before = snapshot(repo)

    with pytest.raises(AppException, match=r"\.editorconfig.*Taskfile\.yml"):
        commands.apply(json=True)
    with pytest.raises(AppException, match=r"\.editorconfig.*Taskfile\.yml"):
        commands.apply(dry_run=True)

    assert asked == []
    assert snapshot(repo) == before


def test_force_all_overwrites_every_blocking_change(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    asked = _terminal(monkeypatch, [])

    commands.apply(force_all=True)

    out = capsys.readouterr().out
    for name in DRIFTED:
        assert "# edit" not in (repo / name).read_text(encoding="utf-8")
        assert f"Overwriting {name} (drift)" in out
    assert asked == []


def test_apply_asking_classifies_once(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _terminal(monkeypatch, ["y", "y"])
    classify = cycle.classify
    calls: list[tuple[str, ...]] = []

    def record(*args: Any, **kwargs: Any) -> Any:
        calls.append(tuple(kwargs["force"]))
        return classify(*args, **kwargs)

    monkeypatch.setattr(cycle, "classify", record)

    commands.apply()

    assert len(calls) == 1
