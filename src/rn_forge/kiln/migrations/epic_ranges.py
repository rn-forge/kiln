"""Move flat epic folders into range folders and relink what pointed at them.

Epic folders used to sit flat under `docs/specs/epics/`; they now live in
`E<a>-E<b>/` range folders. Every repository that predates the
ranges needed it: rn-forge/macsetup, apollo, spendlens, phototidy and twinpath.

Remove it once those repositories have upgraded.
"""

from __future__ import annotations

import re
from pathlib import Path

from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.migrations import relocate
from rn_forge.kiln.migrations.base import Context, Migrated, Move
from rn_forge.kiln.modules.docs import layout

_EPICS = f"docs/{layout.EPICS}"


__all__ = ["migrate"]


def migrate(context: Context) -> Migrated:
    """Move flat epic folders into range folders and relink every reference.

    Under a dry run, computes the moves and the files that would change and
    writes nothing.

    Raises:
        AppException: A move target already exists; nothing is moved.
    """
    return relocate.relocate(
        context, _plan(context.root), _EPICS, _rewrite_paths, paths_everywhere=True
    )


def _plan(root: Path) -> list[Move]:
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


def _rewrite_paths(text: str, moves: list[Move]) -> str:
    names = {m.old.rsplit("/", 1)[1]: m.new.rsplit("/", 2)[1] for m in moves}
    pattern = re.compile(
        r"specs/epics/("
        + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        + r")(?![A-Za-z0-9_-])"
    )

    def replace(match: re.Match[str]) -> str:
        token = re.split(r"[\s(<\"'`]", text[: match.start()])[-1]
        if "://" in token:
            return match.group(0)
        return f"specs/epics/{names[match.group(1)]}/{match.group(1)}"

    return pattern.sub(replace, text)
