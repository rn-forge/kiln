"""Fail when an accepted decision record is over the word limit.

Usage: adr_length_check.py

Counts each `docs/adr/ADR-*.md` as `wc -w` does. Exit 0 when every accepted
record is within the limit, 1 with a finding per record that is not.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 450
CODE = "adr.too-long"
_ACCEPTED = "**Status:** accepted"


def main(root: Path = ROOT) -> int:
    found = 0
    for path in sorted((root / "docs" / "adr").glob("ADR-*.md")):
        text = path.read_text(encoding="utf-8")
        if not any(line.startswith(_ACCEPTED) for line in text.splitlines()):
            continue
        words = len(text.split())
        if words <= LIMIT:
            continue
        found = 1
        print(
            f"{CODE}: docs/adr/{path.name}: {words} words, over the limit of {LIMIT} "
            "— move explanation to docs/architecture/ and rules to "
            "docs/reference/standard-repo.md",
            file=sys.stderr,
        )
    return found


if __name__ == "__main__":
    sys.exit(main())
