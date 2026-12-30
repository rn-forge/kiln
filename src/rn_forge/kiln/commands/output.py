"""How a kiln command reports: JSON-or-text output, artifact rows and findings."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from rn_forge.commons import generation
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln import checks
from rn_forge.kiln.utils import printing

__all__ = [
    "change_rows",
    "emit",
    "emit_rows",
    "fail_on_errors",
    "finding_json",
    "json_mode",
    "report_findings",
]


def json_mode() -> bool:
    """Whether the output mode is JSON, in which the console prints no message."""
    return console.mode is OutputMode.JSON


def emit(payload: Mapping[str, object], text: Callable[[], None]) -> None:
    """Print *payload* as JSON in JSON mode, else call *text* to print the text form."""
    if json_mode():
        console.json(payload)
    else:
        text()


def emit_rows(payload: Mapping[str, object], rows: Sequence[Mapping[str, str]]) -> None:
    """Emit *payload* in JSON mode, else one `key kind action` line per row."""

    def text() -> None:
        for row in rows:
            printing.info("{} {} {}", row["key"], row["kind"], row["action"])

    emit(payload, text)


def finding_json(finding: Finding) -> dict[str, Any]:
    """*finding* as a JSON-ready mapping: every field, `severity` as its value."""
    return {**finding.as_dict(), "severity": finding.severity.value}


def report_findings(
    findings: Sequence[Finding], where: object, what: str = "check(s) failed in"
) -> None:
    """Print each finding, then raise if any is an error.

    Raises:
        AppException: A finding is an error; the message is `"<n> <what> <where>"`.
    """
    for finding in findings:
        printing.finding(finding)
    errors = [finding for finding in findings if finding.is_error]
    if errors:
        raise AppException("{} " + what + " {}", len(errors), where)


def _row(key: str, path: str, kind: str, action: str) -> dict[str, str]:
    return {"key": key, "path": path, "kind": kind, "action": action}


def change_rows(changes: Sequence[generation.Change]) -> list[dict[str, str]]:
    """*changes* as `{key, path, kind, action}` rows."""
    return [
        _row(change.key, change.path, change.kind.value, change.action.value)
        for change in changes
    ]


def fail_on_errors(root: Path, keep: frozenset[str] = frozenset()) -> None:
    """Run `kiln doctor`'s ownership checks over *root*, raising if any is an error.

    A finding whose `path` is in *keep* (a change the user declined) is dropped:
    `kiln doctor` still reports it, but it does not fail the apply.
    """
    findings = checks.run(root, scope="ownership")
    report_findings([f for f in findings if f.path not in keep], root)
