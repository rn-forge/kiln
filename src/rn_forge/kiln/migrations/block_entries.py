"""Forget the whole-file state entries of files kiln now owns a block of.

A file kiln used to own whole and now owns a block of (`.importlinter` since
the block conversion, and the others before it) keeps a whole-file entry in
`state.json`; left there the plan would delete the file. Every repository that
applied before the conversion needed this.

Remove it once every adopter has run `kiln apply` since `.importlinter` became
a block.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.state import StateStore
from rn_forge.commons.generation import ArtifactKind, StateEntry

from rn_forge.kiln.constants import STATE_PATH
from rn_forge.kiln.migrations.base import Context, Migrated
from rn_forge.kiln.modules.core import umbrella

__all__ = ["BLOCK_PATHS", "migrate"]

BLOCK_PATHS = (
    "AGENTS.md",
    ".gitignore",
    ".importlinter",
    ".prettierignore",
    "docs/adr/index.md",
)


def migrate(context: Context) -> Migrated:
    """Drop the non-block entries of every path kiln owns a block of."""
    state_path = context.root / STATE_PATH
    if not state_path.is_file():
        return Migrated()
    store = StateStore(
        state_path,
        entry_type=StateEntry,
        schema_version=umbrella.STATE_SCHEMA_VERSION,
    )
    store = StateStore(
        state_path,
        entry_type=StateEntry,
        schema_version=umbrella.STATE_SCHEMA_VERSION,
        metadata=store.metadata,
    )
    entries = store.load()
    kept = {
        key: entry
        for key, entry in entries.items()
        if entry.kind is ArtifactKind.BLOCK or entry.path not in BLOCK_PATHS
    }
    if len(kept) == len(entries):
        return Migrated()
    if not context.dry_run:
        store.replace_all(kept)
    return Migrated(written=frozenset({Path(STATE_PATH)}))
