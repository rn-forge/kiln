"""Add the derived fence a work page lacks, after its metadata table.

`task docs:generate` used to insert a missing `derived features` or
`derived stories` fence itself. Repositories whose epic and feature pages were
written before the file templates carried the fences needed it; now only
`kiln apply` and `kiln upgrade` add one, and `docs:generate` reports it.

Remove it once every adopter's `state.json` lists `derived_fences`.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.blocks import ManagedBlock

from rn_forge.kiln.migrations.base import Context, Migrated, Writes
from rn_forge.kiln.modules.docs.work.model import (
    BOARD_BLOCK,
    FEATURES_BLOCK,
    STORIES_BLOCK,
    load_work,
    metadata_end,
)

__all__ = ["migrate", "writes"]


def writes(context: Context) -> Writes:
    """The pages :func:`migrate` will fence."""
    return Writes(
        frozenset(path.relative_to(context.root) for path, _ in _fences(context))
    )


def migrate(context: Context) -> Migrated:
    """Fence each epic and feature page that holds neither marker."""
    written: set[Path] = set()
    for path, fenced in _fences(context):
        if not context.dry_run:
            path.write_text(fenced, encoding="utf-8")
        written.add(path.relative_to(context.root))
    return Migrated(written=frozenset(written))


def _fences(context: Context) -> list[tuple[Path, str]]:
    """Each page that lacks its fence, with its fenced text."""
    if not context.config.docs.work:
        return []
    root = context.root
    index = root / "docs" / "specs" / "index.md"
    if not index.is_file():
        return []
    if not _complete(BOARD_BLOCK, index.read_text(encoding="utf-8")):
        return []
    work = load_work(root / "docs")
    pages = [
        (epic.page.path, FEATURES_BLOCK)
        for epic in work.epics
        if any(f.epic_dir == epic.dir for f in work.features)
    ] + [(feature.page.path, STORIES_BLOCK) for feature in work.features]
    fences: list[tuple[Path, str]] = []
    for path, block in pages:
        text = path.read_text(encoding="utf-8")
        fenced = _with_fence(text, block)
        if fenced is not None and fenced != text:
            fences.append((path, fenced))
    return fences


def _complete(block: ManagedBlock, text: str) -> bool:
    try:
        return block.extract(text) is not None
    except AppException:
        return False


def _with_fence(text: str, block: ManagedBlock) -> str | None:
    """*text* with an empty *block* fence after its metadata table.

    Returns `None` when *text* holds either marker already, or has no metadata
    table.
    """
    if block.begin in text or block.end in text:
        return None
    lines = text.splitlines()
    end = metadata_end(lines)
    if end is None:
        return None
    head = "\n".join(lines[:end])
    tail = "\n".join(lines[end:]).lstrip("\n")
    if tail and text.endswith("\n"):
        tail += "\n"
    return f"{head}\n\n{block.render('', '')}" + (f"\n{tail}" if tail else "")
