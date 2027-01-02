"""The docs conventions kiln holds a generated repo to.

What an ADR is named, which statuses it may carry, what a release folder looks
like and which instruction file counts. The epic tree is in :mod:`layout`.
"""

from __future__ import annotations

import re
from pathlib import Path

from rn_forge.commons.fs.blocks import ManagedBlock

__all__ = [
    "ADRS",
    "ADR_FILE",
    "ADR_LABEL",
    "ADR_SHAPE",
    "ADR_STATUSES",
    "IDEAS",
    "INSTRUCTION_BLOCK",
    "INSTRUCTION_FILES",
    "KEBAB_NAME",
    "RELEASES",
    "RELEASE_DIR",
    "RELEASE_RANGE_DIR",
    "RELEASE_RANGE_SHAPE",
    "RELEASE_SHAPE",
    "STATUS_LINE",
    "WORK_TREES",
    "is_work_page",
    "release_range_dir",
]

INSTRUCTION_FILES = ("AGENTS.md",)
"""Root instruction files, in the order they are looked for."""

INSTRUCTION_BLOCK = ManagedBlock("rn-forge kiln", comment="<!--")
"""The fenced block of each instruction file that must carry the docs links."""

KEBAB_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.md$")
"""The naming rule for ordinary content pages."""

STATUS_LINE = re.compile(r"^\*\*Status:\*\*\s*(.+)$", re.MULTILINE)
"""Markdown status-line syntax."""

ADRS = "adr"
ADR_FILE = re.compile(r"^ADR-(\d{4})\.md$")
ADR_STATUSES = re.compile(r"^(proposed|accepted|deprecated)")
ADR_LABEL = "ADR"
ADR_SHAPE = "ADR-<nnnn>.md"

RELEASES = "releases"
RELEASE_DIR = re.compile(r"^release-(\d+)$")
RELEASE_SHAPE = "release-<n>/"
RELEASE_RANGE_DIR = re.compile(r"^R(\d+)-R(\d+)$")
"""A release range folder name."""
RELEASE_RANGE_SHAPE = "R<a>-R<b>/"
"""How a release range folder is written in messages."""


def release_range_dir(number: int) -> str:
    """The `R<a>-R<b>` folder of ten that holds release *number* (at least 1)."""
    if number < 1:
        raise ValueError(f"release number must be at least 1, got {number}")
    first = (number - 1) // 10 * 10 + 1
    return f"R{first}-R{first + 9}"


IDEAS = "specs/ideas"
"""The ideas folder, under the docs root."""

WORK_TREES = ("specs", RELEASES)
"""The docs folders that hold the work-item model."""


def is_work_page(path: Path, docs_root: Path) -> bool:
    """Whether *path* is under one of *docs_root*'s work-item folders."""
    return any(docs_root / tree in path.parents for tree in WORK_TREES)
