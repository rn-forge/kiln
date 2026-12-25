"""The one way `kiln-devops` reports a failure."""

from __future__ import annotations

import sys


def fail(message: str, code: int = 1, *, annotation: bool = False) -> int:
    """Print `kiln-devops: <message>` on stderr and return `code`.

    Args:
        message: What failed.
        code: 1 when a check found a problem, 2 for bad input or usage.
        annotation: Start the line with `::error::`, so GitHub annotates the run.
    """
    marker = "::error::" if annotation else ""
    print(f"{marker}kiln-devops: {message}", file=sys.stderr)
    return code
