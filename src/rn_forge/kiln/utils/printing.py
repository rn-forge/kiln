"""Print messages whose values come from outside kiln.

The console reads `[...]` as Rich markup and removes it, so every value kiln
did not write itself is escaped here. `message` and `question` are kiln's own
literal text, with a `{}` for each value.
"""

from __future__ import annotations

from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.runtime.console import OutputMode, console

__all__ = [
    "confirm",
    "detail",
    "error",
    "finding",
    "info",
    "prompt",
    "success",
    "verbatim",
    "warning",
]


def _escaped(values: tuple[object, ...]) -> list[str]:
    return [console.escape(str(value)) for value in values]


def _question(question: str, values: tuple[object, ...]) -> str:
    return question.format(*_escaped(values)) if values else question


def info(message: str, *values: object) -> None:
    """`console.info`, with each value printed as it is."""
    console.info(message, *_escaped(values))


def success(message: str, *values: object) -> None:
    """`console.success`, with each value printed as it is."""
    console.success(message, *_escaped(values))


def detail(message: str, *values: object) -> None:
    """`console.detail`, with each value printed as it is."""
    console.detail(message, *_escaped(values))


def warning(message: str, *values: object) -> None:
    """`console.warning`, with each value printed as it is."""
    console.warning(message, *_escaped(values))


def error(message: str, *values: object) -> None:
    """`console.error`, with each value printed as it is."""
    console.error(message, *_escaped(values))


def finding(value: Finding) -> None:
    """Print *value* in the style of its severity.

    Off a terminal there is no colour or symbol, so the line names the severity.
    """
    helpers = {Severity.ERROR: error, Severity.WARNING: warning, Severity.INFO: info}
    report = helpers[value.severity]
    if console.mode is OutputMode.RICH:
        report("{}", value)
    else:
        report("{}: {}", value.severity, value)


def confirm(question: str, *values: object, default: bool = False) -> bool:
    """`console.confirm`, with each value shown as it is."""
    return console.confirm(_question(question, values), default=default)


def prompt(question: str, *values: object, default: str | None) -> str:
    """`console.prompt`, with each value shown as it is."""
    return console.prompt(_question(question, values), default=default)


def verbatim(text: str) -> None:
    """Print a block of text exactly: no markup, emoji or wrapping.

    Prints nothing in the `QUIET` and `JSON` modes.
    """
    if console.mode in (OutputMode.RICH, OutputMode.PLAIN):
        console.rich.print(text, markup=False, emoji=False, soft_wrap=True)
