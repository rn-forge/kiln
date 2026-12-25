"""The move a range planner makes, and the changelog that describes it."""

from __future__ import annotations

import re
import urllib.request
from dataclasses import dataclass

from rn_forge.kiln.utils.versions import key

__all__ = ["Move", "changelog_between", "changelog_notes"]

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


def _fetch(url: str) -> str | None:
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.read().decode("utf-8")
    except OSError:
        return None


def changelog_notes(url: str, old: str | None, new: str) -> str:
    """The changelog at *url* after *old* up to *new*, or the URL if unavailable."""
    changelog = _fetch(url)
    if changelog is None:
        return f"release notes: {url}"
    return changelog_between(changelog, old, new)
