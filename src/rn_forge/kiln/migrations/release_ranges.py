"""Move flat release folders into range folders and relink what pointed at them.

Release folders used to sit flat under `docs/releases/`; they now live in
`R<a>-R<b>/` range folders of ten. `release-0` stays where it is. Every
repository that predates the ranges needs it.

Remove it once every adopter's `state.json` lists `release_ranges`.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path

from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.migrations import relocate
from rn_forge.kiln.migrations.base import Context, Migrated, Move, Writes
from rn_forge.kiln.modules.docs import policy

_RELEASES = f"docs/{policy.RELEASES}"


_REWRITE = partial(relocate.rewrite_moved_paths, prefix="releases/")

__all__ = ["migrate", "writes"]


def writes(context: Context) -> Writes:
    """The folders :func:`migrate` will move and the files it will relink."""
    return relocate.writes(
        context.root,
        _plan(context),
        _REWRITE,
        paths_everywhere=False,
    )


def migrate(context: Context) -> Migrated:
    """Move flat release folders into range folders and relink every reference.

    Under a dry run, computes the moves and the files that would change and
    writes nothing.

    Raises:
        AppException: A move target already exists; nothing is moved.
    """
    return relocate.relocate(
        context,
        _plan(context),
        _RELEASES,
        _REWRITE,
        paths_everywhere=False,
    )


def _plan(context: Context) -> list[Move]:
    if not context.config.docs.work:
        return []
    root = context.root
    releases = root / _RELEASES
    if not releases.is_dir():
        return []
    moves: list[Move] = []
    for folder in sorted(releases.iterdir(), key=_release_key):
        found = policy.RELEASE_DIR.match(folder.name)
        if found is None or not folder.is_dir() or int(found.group(1)) < 1:
            continue
        moves.append(
            Move(
                f"{_RELEASES}/{folder.name}",
                f"{_RELEASES}/{policy.release_range_dir(int(found.group(1)))}"
                f"/{folder.name}",
            )
        )
    for move in moves:
        if (root / move.new).exists():
            raise AppException(
                f"Cannot move {move.old} to {move.new}: the target exists"
            )
    return moves


def _release_key(folder: Path) -> tuple[int, str]:
    found = policy.RELEASE_DIR.match(folder.name)
    return (int(found.group(1)) if found else 0, folder.name)
