"""Values kiln did not write are printed as they are."""

from __future__ import annotations

import ast
import io
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from rich.console import Console
from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.runtime.console import DEFAULT_THEME, OutputMode, console

from rn_forge.kiln.utils import printing

VALUE = "a[repository]b [/x] [red]c"
SOURCES = Path(__file__).parents[2] / "src" / "rn_forge" / "kiln"


@pytest.fixture(autouse=True)
def _plain_console() -> Iterator[None]:
    mode = console.mode
    console.set_mode(OutputMode.PLAIN)
    yield
    console.set_mode(mode)


@pytest.mark.parametrize("name", ["info", "success", "detail", "warning", "error"])
def test_a_value_in_brackets_is_printed_as_it_is(
    name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    helper: Callable[..., None] = getattr(printing, name)

    helper("{}", VALUE)

    captured = capsys.readouterr()
    printed = captured.out + captured.err
    assert VALUE in printed
    assert "\\" not in printed


@pytest.mark.parametrize(
    ("ask", "answer"),
    [
        (lambda: printing.confirm("Keep {}?", VALUE), "y\n"),
        (lambda: printing.prompt("Keep {}?", VALUE, default=None), "yes\n"),
    ],
    ids=["confirm", "prompt"],
)
def test_a_question_shows_a_value_in_brackets(
    ask: Callable[[], object],
    answer: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(answer))

    ask()

    printed = capsys.readouterr().out
    assert VALUE in printed
    assert "\\" not in printed


def test_verbatim_keeps_brackets_and_long_lines(
    capsys: pytest.CaptureFixture[str],
) -> None:
    line = ("[table] " + "word " * 60)[:300]

    printing.verbatim(line)

    assert capsys.readouterr().out == line + "\n"


def test_verbatim_prints_nothing_in_json_mode(
    capsys: pytest.CaptureFixture[str],
) -> None:
    console.set_mode(OutputMode.JSON)

    printing.verbatim("[table]")

    assert capsys.readouterr().out == ""


def _finding(severity: Severity) -> Finding:
    return Finding("x.y", severity, "message", path="a.toml")


@pytest.mark.parametrize(
    ("severity", "stream"),
    [(Severity.ERROR, "err"), (Severity.WARNING, "err"), (Severity.INFO, "out")],
)
def test_a_finding_names_its_severity_off_a_terminal(
    severity: Severity, stream: str, capsys: pytest.CaptureFixture[str]
) -> None:
    printing.finding(_finding(severity))

    captured = capsys.readouterr()
    line = f"{severity.value}: a.toml: [x.y] message\n"
    assert getattr(captured, stream) == line
    assert captured.out + captured.err == line


def _terminal() -> tuple[Console, Callable[[], str]]:
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="utf-8")
    terminal = Console(
        force_terminal=True,
        theme=DEFAULT_THEME,
        file=stream,
        highlight=False,
        color_system="standard",
        no_color=False,
    )

    def printed() -> str:
        stream.flush()
        return raw.getvalue().decode("utf-8")

    return terminal, printed


@pytest.mark.parametrize(
    ("severity", "symbol", "style"),
    [
        (Severity.ERROR, "✗ ", "\x1b[1;31m"),
        (Severity.WARNING, "! ", "\x1b[33m"),
        (Severity.INFO, "", ""),
    ],
)
def test_a_finding_shows_its_symbol_on_a_terminal(
    severity: Severity, symbol: str, style: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    out, printed_out = _terminal()
    err, printed_err = _terminal()
    monkeypatch.setattr(console, "_out", out)
    monkeypatch.setattr(console, "_err", err)
    console.set_mode(OutputMode.RICH)

    printing.finding(_finding(severity))

    printed = printed_out() + printed_err()
    plain = re.sub(r"\x1b\[[0-9;]*m", "", printed)
    assert plain == f"{symbol}a.toml: [x.y] message\n"
    assert printed.startswith(style or symbol + "a.toml")


def test_a_finding_prints_nothing_in_json_mode(
    capsys: pytest.CaptureFixture[str],
) -> None:
    console.set_mode(OutputMode.JSON)

    for severity in Severity:
        printing.finding(_finding(severity))

    captured = capsys.readouterr()
    assert captured.out + captured.err == ""


def _dotted(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else ""


def test_no_command_prints_past_the_helpers() -> None:
    interpreting = {
        f"console.{name}"
        for name in (
            "info",
            "success",
            "detail",
            "warning",
            "error",
            "confirm",
            "prompt",
        )
    }
    found: list[str] = []
    for path in sorted(SOURCES.rglob("*.py")):
        relative = path.relative_to(SOURCES)
        if relative.parts[0] == "devops" or relative == Path("utils/printing.py"):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            name = _dotted(node.func)
            if name in interpreting or (
                name in ("console.print", "console.rich.print")
                and "markup" not in {keyword.arg for keyword in node.keywords}
            ):
                found.append(f"{relative.as_posix()}:{node.lineno} {name}")

    assert found == []
