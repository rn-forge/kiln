"""The move a range planner makes, and the changelog slice that describes it."""

from __future__ import annotations

import re
from dataclasses import dataclass

from rn_forge.kiln.utils.versions import key

__all__ = ["Move", "changelog_between"]

_HEADING = re.compile(r"^## \[?(\d+\.\d+\.\d+)\]?")


@dataclass(frozen=True)
class Move:
    """A dependency that moves to a new range; `old` is None for one that is added."""

    path: str
    name: str
    old: str | None
    new: str
    old_floor: str | None
    breaking: bool


def changelog_between(changelog: str, old: str | None, new: str) -> str:
    """The `## ` sections of *changelog* after *old* up to and including *new*."""
    sections: list[str] = []
    for section in re.split(r"(?m)(?=^## )", changelog):
        heading = _HEADING.match(section)
        if not heading:
            continue
        version = key(heading.group(1))
        if (old is None or key(old) < version) and version <= key(new):
            sections.append(section.rstrip())
    return "\n\n".join(sections)
