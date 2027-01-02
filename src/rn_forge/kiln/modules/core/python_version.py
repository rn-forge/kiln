"""Whether `.python-version` names a Python older than kiln's minimum."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from rn_forge.kiln.modules.core import versions

__all__ = ["PATH", "PythonVersion", "read"]

PATH = Path(".python-version")

_VERSION = re.compile(r"(\d+)\.(\d+)(?:\.\d+)?(?:(?:a|b|rc)\d+)?t?")
# The line `uv` and the setup action read: the first neither blank nor a comment.
_NAMED = re.compile(r"^[ \t]*(?P<version>[^#\s]\S*)", re.MULTILINE)


@dataclass(frozen=True)
class PythonVersion:
    """What `.python-version` names, and what an apply would write there."""

    current: str | None  # the version as written; None for a missing file
    before: str  # the file's text; "" for a missing file
    after: str  # the text an apply leaves; equals `before` when it writes nothing
    readable: bool  # False when the file names no version kiln can read

    @property
    def raised(self) -> bool:
        """Whether an apply would write the file."""
        return self.after != self.before


def read(root: Path) -> PythonVersion:
    """Read `.python-version` under *root* and decide what an apply leaves in it."""
    minimum = versions.PYTHON_VERSION
    try:
        # newline="" keeps CRLF.
        with (root / PATH).open(encoding="utf-8", newline="") as handle:
            text = handle.read()
    except FileNotFoundError:
        return PythonVersion(None, "", f"{minimum}\n", readable=True)
    named = _NAMED.search(text)
    current = named["version"] if named else None
    parsed = _VERSION.fullmatch(current or "")
    if named is None or parsed is None:
        return PythonVersion(current, text, text, readable=False)
    after = text
    # Numbers, not text: 3.9 is older than 3.14.
    if (int(parsed[1]), int(parsed[2])) < tuple(map(int, minimum.split("."))):
        start, end = named.span("version")
        after = f"{text[:start]}{minimum}{text[end:]}"
    return PythonVersion(current, text, after, readable=True)
