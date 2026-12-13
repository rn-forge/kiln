"""The epic tree: where epics, range folders and feature pages live, and how they are named."""

from __future__ import annotations

import re

__all__ = [
    "EPICS",
    "EPIC_DIR",
    "EPIC_INDEXES",
    "EPIC_RANGE",
    "EPIC_SHAPE",
    "FEATURE_GLOB",
    "FEATURE_PAGE",
    "FEATURE_SHAPE",
    "RANGE_DIR",
    "RANGE_SHAPE",
    "epic_range",
    "range_dir",
    "range_label",
]

EPICS = "specs/epics"
"""The epic tree, under the docs root."""

EPIC_RANGE = 10
"""How many epic numbers one range of the epic list spans."""

RANGE_DIR = re.compile(r"^E(\d+)-E(\d+)$")
EPIC_DIR = re.compile(r"^E(\d+)-[a-z0-9-]+$")
FEATURE_PAGE = re.compile(r"^F(\d+)\.(\d+)-[a-z0-9-]+\.md$")
FEATURE_GLOB = "F*.md"
EPIC_INDEXES = "E*-E*/E*-*/index.md"
"""Glob under :data:`EPICS` for every epic page."""

RANGE_SHAPE = "E<a>-E<b>/"
EPIC_SHAPE = "E<n>-<kebab-name>/"
FEATURE_SHAPE = "F<n>.<m>-<kebab-name>.md"


def epic_range(number: int) -> tuple[int, int]:
    """The inclusive `(lo, hi)` epic numbers of the range holding *number*."""
    lo = (number - 1) // EPIC_RANGE * EPIC_RANGE + 1
    return lo, lo + EPIC_RANGE - 1


def range_dir(number: int) -> str:
    """The range folder name holding epic *number*, such as `E21-E30`."""
    lo, hi = epic_range(number)
    return f"E{lo}-E{hi}"


def range_label(lo: int, hi: int) -> str:
    """The heading text of a range, such as `E1–E10`."""
    return f"E{lo}–E{hi}"
