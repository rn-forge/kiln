"""Move flat epic folders into range folders and relink what pointed at them.

Epic folders used to sit flat under `docs/specs/epics/`; they now live in
`E<a>-E<b>/` range folders. Every mkdocs-profile repository that predates the
ranges needed it: rn-forge/macsetup, apollo, spendlens, phototidy and twinpath.

Remove it once those repositories have upgraded.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils

from rn_forge.kiln.migrations.base import Context, Migrated, Move
from rn_forge.kiln.modules.core import umbrella
from rn_forge.kiln.modules.core.process import run
from rn_forge.kiln.modules.docs import parsed

_EPICS = "docs/specs/epics"
_FLAT_EPIC = re.compile(r"^E(\d+)-[a-z0-9-]+$")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_INLINE_TARGET = re.compile(r"(\]\()([^()\s]*)")
_REFERENCE_TARGET = re.compile(r"^(\s{0,3}\[[^\]]+\]:\s*)(\S+)")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


__all__ = ["migrate"]


def migrate(context: Context) -> Migrated:
    """Move flat epic folders into range folders and relink every reference.

    Under a dry run, computes the moves and the files that would change and
    writes nothing.

    Raises:
        AppException: A move target already exists; nothing is moved.
    """
    if context.config.docs_profile != "mkdocs":
        return Migrated()
    root, dry_run = context.root, context.dry_run
    moves = _plan(root)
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
        if new.endswith(".md"):
            updated = _relink(updated, old, new, moves)
        updated = _rewrite_paths(updated, moves)
        if updated != text:
            relinked.append(new)
            if not dry_run:
                path.write_text(updated, encoding="utf-8")
    ordered = tuple(sorted(relinked))
    return Migrated(
        tuple(moves),
        ordered,
        frozenset({Path(_EPICS), *map(Path, ordered)}),
    )


def _plan(root: Path) -> list[Move]:
    epics = root / _EPICS
    if not epics.is_dir():
        return []
    moves: list[Move] = []
    for folder in sorted(epics.iterdir(), key=_epic_key):
        found = _FLAT_EPIC.match(folder.name)
        if found is None or not folder.is_dir():
            continue
        lo, hi = parsed.epic_range(int(found.group(1)))
        moves.append(
            Move(f"{_EPICS}/{folder.name}", f"{_EPICS}/E{lo}-E{hi}/{folder.name}")
        )
    for move in moves:
        if (root / move.new).exists():
            raise AppException(
                f"Cannot move {move.old} to {move.new}: the target exists"
            )
    return moves


def _epic_key(folder: Path) -> tuple[int, str]:
    found = _FLAT_EPIC.match(folder.name)
    return (int(found.group(1)) if found else 0, folder.name)


def _managed_paths(root: Path) -> set[str]:
    state_path = root / umbrella.STATE_PATH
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

    def rewrite(target: str) -> str:
        if not target or target.startswith(("/", "#")) or _SCHEME.match(target):
            return target
        path, hash_, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(old_dir, path))
        mapped = _map(resolved, forward)
        if mapped == resolved and old_dir == new_dir:
            return target
        relative = posixpath.relpath(mapped, new_dir or ".")
        if path.endswith("/"):
            relative += "/"
        return relative + hash_ + anchor

    lines = text.split("\n")
    fenced = _fenced(lines)
    for i, line in enumerate(lines):
        if fenced[i]:
            continue
        reference = _REFERENCE_TARGET.match(line)
        if reference is not None:
            lines[i] = (
                reference.group(1)
                + rewrite(reference.group(2))
                + line[reference.end() :]
            )
            continue
        lines[i] = _INLINE_TARGET.sub(lambda m: m.group(1) + rewrite(m.group(2)), line)
    return "\n".join(lines)


def _fenced(lines: list[str]) -> list[bool]:
    """Whether each line is a fence line or sits inside a fenced block."""
    flags: list[bool] = []
    fence = ""
    for line in lines:
        found = _FENCE.match(line)
        if not fence:
            fence = found.group(1) if found else ""
            flags.append(bool(fence))
        else:
            flags.append(True)
            if (
                found
                and found.group(1)[0] == fence[0]
                and len(found.group(1)) >= len(fence)
                and not line.strip().strip(fence[0])
            ):
                fence = ""
    return flags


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
