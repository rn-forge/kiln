"""The move-and-relink core the range migrations share.

Each range migration plans its moves and says how to rewrite path strings; this
module renames the folders and relinks every file that pointed at them.

Remove it with the last of the range migrations.
"""

from __future__ import annotations

import posixpath
from collections.abc import Callable
from pathlib import Path

from rn_forge.commons.fs.documents import DocumentUtils

from rn_forge.kiln.constants import STATE_PATH
from rn_forge.kiln.migrations.base import Context, Migrated, Move
from rn_forge.kiln.modules.core.process import run
from rn_forge.kiln.modules.docs import links

__all__ = ["relocate"]


def relocate(
    context: Context,
    moves: list[Move],
    area: str,
    rewrite_paths: Callable[[str, list[Move]], str],
    *,
    paths_everywhere: bool,
) -> Migrated:
    """Rename the *moves* and relink every file that referred to them.

    Under a dry run, computes the files that would change and writes nothing.
    Link targets are rebased in `.md` files; *rewrite_paths* rewrites path
    strings in every file when *paths_everywhere*, else in `.md` files only.
    """
    root, dry_run = context.root, context.dry_run
    if not moves:
        return Migrated()
    if not dry_run:
        for move in moves:
            target = root / move.new
            target.parent.mkdir(parents=True, exist_ok=True)
            (root / move.old).rename(target)
    managed = _managed_paths(root)
    relinked: list[str] = []
    for old, new in _files(root, moves, dry_run):
        if old in managed or new in managed:
            continue
        path = root / (old if dry_run else new)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        updated = text
        markdown = new.endswith(".md")
        if markdown:
            updated = _relink(updated, old, new, moves)
        if paths_everywhere or markdown:
            updated = rewrite_paths(updated, moves)
        if updated != text:
            relinked.append(new)
            if not dry_run:
                path.write_text(updated, encoding="utf-8")
    ordered = tuple(sorted(relinked))
    return Migrated(
        tuple(moves),
        ordered,
        frozenset({Path(area), *map(Path, ordered)}),
    )


def _managed_paths(root: Path) -> set[str]:
    state_path = root / STATE_PATH
    if not state_path.is_file():
        return set()
    entries = DocumentUtils.read(state_path).get("entries", {})
    return {
        entry.get("path", key)
        for key, entry in entries.items()
        if entry.get("kind") == "managed"
    }


def _files(root: Path, moves: list[Move], dry_run: bool) -> list[tuple[str, str]]:
    """The `(old, new)` repository paths of every file to consider."""
    listed = run(
        "git-ls-files",
        "git",
        "-C",
        root,
        "ls-files",
        "--cached",
        "--others",
        "--exclude-standard",
        "-z",
    ).stdout
    pairs: set[tuple[str, str]] = set()
    for path in (listed or "").split("\0"):
        if not path or not (root / path).is_file():
            continue
        if dry_run:
            pairs.add((path, _map(path, [(m.old, m.new) for m in moves])))
        else:
            pairs.add((_map(path, [(m.new, m.old) for m in moves]), path))
    return sorted(pairs)


def _map(path: str, prefixes: list[tuple[str, str]]) -> str:
    for source, target in prefixes:
        if path == source or path.startswith(source + "/"):
            return target + path[len(source) :]
    return path


def _relink(text: str, old: str, new: str, moves: list[Move]) -> str:
    forward = [(m.old, m.new) for m in moves]
    old_dir = posixpath.dirname(old)
    new_dir = posixpath.dirname(new)
    return links.rewrite_targets(
        text,
        lambda target: links.rebase(
            target, old_dir, new_dir, move=lambda path: _map(path, forward)
        ),
    )
