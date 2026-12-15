"""Plan, write and describe upgrades to rn-forge requirements."""

from __future__ import annotations

import urllib.request
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import cast

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import PYKIT_RAW
from rn_forge.kiln.modules.core.tooling import distribution
from rn_forge.kiln.modules.python.checks.rn_forge_deps import (
    governed,
    workspace_members,
)
from rn_forge.kiln.utils import versions
from rn_forge.kiln.utils.ranges import Move, changelog_between

__all__ = ["Move", "plan", "release_notes", "write"]


def _arrays(document: Mapping[str, object]) -> Iterator[list[object]]:
    for value in (
        DictUtils.get(document, "project.dependencies"),
        *DictUtils.get_mapping(document, "project.optional-dependencies").values(),
        *DictUtils.get_mapping(document, "dependency-groups").values(),
    ):
        if isinstance(value, list):
            yield cast("list[object]", value)


def _move(relative: Path, entry: str, members: frozenset[str]) -> Move | None:
    name = distribution(entry)
    if not governed(name) or name not in archetypes.RN_FORGE_TAGS or name in members:
        return None

    version = archetypes.RN_FORGE_TAGS[name].rpartition("-v")[2]
    old_floor = versions.floor(entry)
    if old_floor is not None and versions.key(old_floor) >= versions.key(version):
        return None

    req = versions.requirement(entry)
    if req is None:
        return None
    ceiling = versions.ceiling(version)
    breaking = req.url is not None or not any(
        s.operator == "<" and s.version == ceiling for s in req.specifier
    )
    new = req.name
    if req.extras:
        new += "[" + ",".join(sorted(req.extras)) + "]"
    new += f">={version},<{ceiling}"
    if req.marker:
        new += f"; {req.marker}"
    return Move(relative.as_posix(), name, entry, new, old_floor, breaking)


def plan(config: KilnConfig, root: Path) -> list[Move]:
    """Find all requirements below kiln's pin table in the repository."""
    members = workspace_members(config, root)
    moves: list[Move] = []
    for relative in archetypes.pyproject_paths(config):
        path = root / relative
        if path.exists():
            for entries in _arrays(DocumentUtils.read(path)):
                for entry in entries:
                    if isinstance(entry, str) and (
                        move := _move(relative, entry, members)
                    ):
                        moves.append(move)
    return moves


def write(root: Path, moves: list[Move]) -> None:
    """Replace the planned requirements in place, preserving TOML layout."""
    by_path: dict[str, dict[str, str]] = {}
    for move in moves:
        if move.old is not None:
            by_path.setdefault(move.path, {})[move.old] = move.new

    for relative, replacements in by_path.items():
        path = root / relative
        document = DocumentUtils.read_document(path)
        for entries in _arrays(document):
            for index, entry in enumerate(entries):
                if isinstance(entry, str) and entry in replacements:
                    entries[index] = replacements[entry]
        DocumentUtils.write_document(path, document)


def _fetch(url: str) -> str | None:
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.read().decode("utf-8")
    except OSError:
        return None


def release_notes(move: Move) -> str:
    """Return the changelog sections for a move, or the URL if unavailable."""
    name = move.name
    tag = archetypes.RN_FORGE_TAGS[name]
    url = f"{PYKIT_RAW}/{tag}/packages/{name}/CHANGELOG.md"
    changelog = _fetch(url)
    if changelog is None:
        return f"release notes: {url}"
    return changelog_between(changelog, move.old_floor, tag.rpartition("-v")[2])
