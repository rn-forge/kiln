"""Move flat epic folders into range folders and relink what pointed at them.

Epic folders used to sit flat under `docs/specs/epics/`; they now live in
`E<a>-E<b>/` range folders. Every repository that predates the
ranges needed it: rn-forge/macsetup, apollo, spendlens, phototidy and twinpath.

Remove it once every adopter's `state.json` lists `epic_ranges`.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path

from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.migrations import relocate
from rn_forge.kiln.migrations.base import Context, Migrated, Move, Writes
from rn_forge.kiln.modules.docs import layout

_EPICS = f"docs/{layout.EPICS}"


_REWRITE = partial(relocate.rewrite_moved_paths, prefix="specs/epics/")

__all__ = ["migrate", "writes"]


def writes(context: Context) -> Writes:
    """The folders :func:`migrate` will move and the files it will relink."""
    return relocate.writes(
        context.root,
        _plan(context),
        _REWRITE,
        paths_everywhere=True,
    )


def migrate(context: Context) -> Migrated:
    """Move flat epic folders into range folders and relink every reference.

    Under a dry run, computes the moves and the files that would change and
    writes nothing.

    Raises:
        AppException: A move target already exists; nothing is moved.
    """
    return relocate.relocate(
        context,
        _plan(context),
        _EPICS,
        _REWRITE,
        paths_everywhere=True,
    )


def _plan(context: Context) -> list[Move]:
    if not context.config.docs.work:
        return []
    root = context.root
    epics = root / _EPICS
    if not epics.is_dir():
        return []
    moves: list[Move] = []
    for folder in sorted(epics.iterdir(), key=_epic_key):
        found = layout.EPIC_DIR.match(folder.name)
        if found is None or not folder.is_dir():
            continue
        moves.append(
            Move(
                f"{_EPICS}/{folder.name}",
                f"{_EPICS}/{layout.range_dir(int(found.group(1)))}/{folder.name}",
            )
        )
    for move in moves:
        if (root / move.new).exists():
            raise AppException(
                f"Cannot move {move.old} to {move.new}: the target exists"
            )
    return moves


def _epic_key(folder: Path) -> tuple[int, str]:
    found = layout.EPIC_DIR.match(folder.name)
    return (int(found.group(1)) if found else 0, folder.name)
