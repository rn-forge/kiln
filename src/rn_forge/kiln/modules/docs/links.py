"""Reading local links from Markdown, and rewriting them when pages move."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Callable

from rn_forge.kiln.modules.docs import parsed

__all__ = ["local_paths", "rebase", "rewrite_targets"]

_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_INLINE_TARGET = re.compile(r"(\]\()([^()\s]*)")
_REFERENCE_TARGET = re.compile(r"^(\s{0,3}\[[^\]]+\]:\s*)(\S+)")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def local_paths(text: str) -> tuple[str, ...]:
    """The path part of each local link in *text*, anchor removed, empty ones dropped."""
    return tuple(
        path for link in parsed.local_links(text) if (path := link.partition("#")[0])
    )


def rebase(
    target: str,
    source_dir: str,
    dest_dir: str,
    move: Callable[[str], str] = lambda path: path,
) -> str:
    """*target*, written from *source_dir*, as written from *dest_dir*."""
    if not target or target.startswith(("/", "#")) or _SCHEME.match(target):
        return target
    path, hash_, anchor = target.partition("#")
    resolved = posixpath.normpath(posixpath.join(source_dir, path))
    mapped = move(resolved)
    if mapped == resolved and posixpath.normpath(
        source_dir or "."
    ) == posixpath.normpath(dest_dir or "."):
        return target
    relative = posixpath.relpath(mapped, dest_dir or ".")
    if path.endswith("/"):
        relative += "/"
    return relative + hash_ + anchor


def rewrite_targets(text: str, rewrite: Callable[[str], str]) -> str:
    """Apply *rewrite* to every inline and reference-definition target outside fences."""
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
