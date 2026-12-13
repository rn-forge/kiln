"""Add the derived fence a work page lacks, after its metadata table.

`task docs:generate` used to insert a missing `derived features` or
`derived stories` fence itself. Repositories whose epic and feature pages were
written before the file templates carried the fences needed it; now only
`kiln apply` and `kiln upgrade` add one, and `docs:generate` reports it.

Remove it once every adopter's spec pages carry their fences — the file
templates in `docs/specs/_structure.md` already do.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.blocks import ManagedBlock

from rn_forge.kiln.migrations.base import Context, Migrated
from rn_forge.kiln.modules.docs.work.model import (
    BOARD_BLOCK,
    FEATURES_BLOCK,
    STORIES_BLOCK,
    load_work,
    metadata_end,
)

__all__ = ["migrate"]


def migrate(context: Context) -> Migrated:
    """Fence each epic and feature page that holds neither marker."""
    root = context.root
    index = root / "docs" / "specs" / "index.md"
    if context.config.docs_profile != "mkdocs" or not index.is_file():
        return Migrated()
    if not _complete(BOARD_BLOCK, index.read_text(encoding="utf-8")):
        return Migrated()
    work = load_work(root / "docs")
    pages = [
        (epic.page.path, FEATURES_BLOCK)
        for epic in work.epics
        if any(f.epic_dir == epic.dir for f in work.features)
    ] + [(feature.page.path, STORIES_BLOCK) for feature in work.features]
    written: set[Path] = set()
    for path, block in pages:
        text = path.read_text(encoding="utf-8")
        fenced = _with_fence(text, block)
        if fenced is None or fenced == text:
            continue
        if not context.dry_run:
            path.write_text(fenced, encoding="utf-8")
        written.add(path.relative_to(root))
    return Migrated(written=frozenset(written))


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
