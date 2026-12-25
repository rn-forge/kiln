"""The move-and-relink core the range migrations share.

Each range migration plans its moves; this module renames the folders, rewrites
the moved paths for a migration's prefix, and relinks every file that pointed at
them.

Remove it with the last of the range migrations.
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Callable
from pathlib import Path

from rn_forge.commons.fs.documents import DocumentUtils

from rn_forge.kiln.constants import STATE_PATH
from rn_forge.kiln.migrations.base import Context, Migrated, Move, Writes
from rn_forge.kiln.modules.core.process import run
from rn_forge.kiln.modules.docs import links

__all__ = ["relocate", "rewrite_moved_paths", "rewrites", "writes"]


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
    root = context.root
    if not moves:
        return Migrated()
    changed = rewrites(root, moves, rewrite_paths, paths_everywhere=paths_everywhere)
    if not context.dry_run:
        for move in moves:
            target = root / move.new
            target.parent.mkdir(parents=True, exist_ok=True)
            (root / move.old).rename(target)
        for _, new, text in changed:
            (root / new).write_text(text, encoding="utf-8")
    ordered = tuple(sorted(new for _, new, _ in changed))
    return Migrated(
        tuple(moves),
        ordered,
        frozenset({Path(area), *map(Path, ordered)}),
    )


def rewrites(
    root: Path,
    moves: list[Move],
    rewrite_paths: Callable[[str, list[Move]], str],
    *,
    paths_everywhere: bool,
) -> list[tuple[str, str, str]]:
    """`(old, new, text)` for every file the *moves* leave stale. Call before moving."""
    managed = _managed_paths(root)
    changed: list[tuple[str, str, str]] = []
    for old, new in _files(root, moves):
        path = root / old
        # A link's target is read under its own name, and a link into a moved
        # folder dangles after the rename.
        if old in managed or new in managed or path.is_symlink():
            continue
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
            changed.append((old, new, updated))
    return changed


def writes(
    root: Path,
    moves: list[Move],
    rewrite_paths: Callable[[str, list[Move]], str],
    *,
    paths_everywhere: bool,
) -> Writes:
    """The old paths the *moves* will relink, and the moves."""
    changed = (
        rewrites(root, moves, rewrite_paths, paths_everywhere=paths_everywhere)
        if moves
        else []
    )
    return Writes(frozenset(Path(old) for old, _, _ in changed), tuple(moves))


def rewrite_moved_paths(text: str, moves: list[Move], *, prefix: str) -> str:
    """Rewrite each `<prefix><folder>` in *text* to where the folder moved.

    A path inside a URL is left alone.
    """
    names = {m.old.rsplit("/", 1)[1]: m.new.rsplit("/", 2)[1] for m in moves}
    pattern = re.compile(
        re.escape(prefix)
        + "("
        + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        + r")(?![A-Za-z0-9_-])"
    )

    def replace(match: re.Match[str]) -> str:
        token = re.split(r"[\s(<\"'`]", text[: match.start()])[-1]
        if "://" in token:
            return match.group(0)
        return f"{prefix}{names[match.group(1)]}/{match.group(1)}"

    return pattern.sub(replace, text)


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


def _files(root: Path, moves: list[Move]) -> list[tuple[str, str]]:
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
    forward = [(m.old, m.new) for m in moves]
    return sorted(
        {
            (path, _map(path, forward))
            for path in (listed or "").split("\0")
            if path and (root / path).is_file()
        }
    )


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
