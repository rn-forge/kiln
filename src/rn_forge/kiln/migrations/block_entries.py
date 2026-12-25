"""Forget the whole-file state entries of files kiln now owns a block of.

A file kiln used to own whole and now owns a block of (`.importlinter` since
the block conversion, and the others before it) keeps a whole-file entry in
`state.json`; left there the plan would delete the file. Every repository that
applied before the conversion needed this.

Remove it once every adopter's `state.json` lists `block_entries`.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.state import StateStore
from rn_forge.commons.generation import ArtifactKind, StateEntry

from rn_forge.kiln.constants import STATE_PATH
from rn_forge.kiln.migrations.base import Context, Migrated, Writes
from rn_forge.kiln.modules.core import umbrella

__all__ = ["BLOCK_PATHS", "migrate", "writes"]

BLOCK_PATHS = (
    "AGENTS.md",
    ".gitignore",
    ".importlinter",
    ".prettierignore",
    "docs/adr/index.md",
)


def writes(context: Context) -> Writes:
    """`state.json`, when :func:`migrate` will drop an entry from it."""
    if _kept(context.root) is None:
        return Writes()
    return Writes(frozenset({Path(STATE_PATH)}))


def migrate(context: Context) -> Migrated:
    """Drop the non-block entries of every path kiln owns a block of."""
    result = _kept(context.root)
    if result is None:
        return Migrated()
    store, kept = result
    if not context.dry_run:
        store.replace_all(kept)
    return Migrated(written=frozenset({Path(STATE_PATH)}))


def _kept(root: Path) -> tuple[StateStore[StateEntry], dict[str, StateEntry]] | None:
    """The state store and the entries to keep; `None` when nothing is to drop."""
    state_path = root / STATE_PATH
    if not state_path.is_file():
        return None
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
        return None
    return store, kept
