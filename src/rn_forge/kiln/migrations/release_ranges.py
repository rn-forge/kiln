"""Move flat release folders into range folders and relink what pointed at them.

Release folders used to sit flat under `docs/releases/`; they now live in
`R<a>-R<b>/` range folders of ten. `release-0` stays where it is. Every
repository that predates the ranges needs it.

Remove it once the repositories with flat release folders have upgraded.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path

from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.migrations import relocate
from rn_forge.kiln.migrations.base import Context, Migrated, Move
from rn_forge.kiln.modules.docs import policy

_RELEASES = f"docs/{policy.RELEASES}"


__all__ = ["migrate"]


def migrate(context: Context) -> Migrated:
    """Move flat release folders into range folders and relink every reference.

    Under a dry run, computes the moves and the files that would change and
    writes nothing.

    Raises:
        AppException: A move target already exists; nothing is moved.
    """
    return relocate.relocate(
        context,
        _plan(context.root),
        _RELEASES,
        partial(relocate.rewrite_moved_paths, prefix="releases/"),
        paths_everywhere=False,
    )


def _plan(root: Path) -> list[Move]:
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
