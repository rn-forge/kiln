"""Plan, write and describe upgrades to ngkit packages and their peer floors."""

from __future__ import annotations

import re
import urllib.request
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln.constants import NGKIT_RAW, NGKIT_REPO, NODE_DEPENDENCY_FIELDS
from rn_forge.kiln.modules.node.angular import (
    NGKIT_PACKAGES,
    NGKIT_PEER_FLOORS,
    NGKIT_RANGE,
    NGKIT_VERSION,
)
from rn_forge.kiln.utils import versions
from rn_forge.kiln.utils.ranges import Move, changelog_between

__all__ = ["PACKAGE_JSON", "Move", "plan", "release_notes", "write"]

PACKAGE_JSON = "package.json"
"""The root `package.json` that holds the application's dependencies."""

_TARBALL = re.compile(rf"^{re.escape(NGKIT_REPO)}/releases/download/v(\d+\.\d+\.\d+)/")


def _dependencies(document: Mapping[str, Any]) -> dict[str, str]:
    found: dict[str, str] = {}
    for section in NODE_DEPENDENCY_FIELDS:
        for name, spec in DictUtils.get_mapping(document, section).items():
            found[name] = str(spec)
    return found


def _ngkit(package: str, spec: str) -> Move | None:
    tarball = _TARBALL.match(spec)
    if tarball:
        old = tarball.group(1)
    else:
        plain = versions.npm_range(spec)
        if plain is None or plain[0] == ">=":
            return None
        old = plain[1]
        if versions.key(old) >= versions.key(NGKIT_VERSION):
            return None
    breaking = versions.ceiling(old) != versions.ceiling(NGKIT_VERSION)
    return Move(PACKAGE_JSON, package, spec, NGKIT_RANGE, old, breaking)


def _peer(package: str, spec: str | None, floor: str) -> Move | None:
    if spec is None:
        return Move(PACKAGE_JSON, package, None, f"^{floor}", None, False)
    match = versions.npm_range(spec)
    if match is None or match[0] == ">=":
        return None
    operator, old = match
    if versions.key(old) >= versions.key(floor):
        return None
    return Move(PACKAGE_JSON, package, spec, f"{operator}{floor}", old, False)


def plan(root: Path) -> list[Move]:
    """Find the ngkit dependencies to move and the peers below their floors."""
    path = root / PACKAGE_JSON
    if not path.exists():
        return []
    dependencies = _dependencies(DocumentUtils.read(path))
    moves: list[Move] = []
    for package in NGKIT_PACKAGES:
        if package not in dependencies:
            continue
        if move := _ngkit(package, dependencies[package]):
            moves.append(move)
        for peer, floor in NGKIT_PEER_FLOORS.get(package, {}).items():
            if move := _peer(peer, dependencies.get(peer), floor):
                moves.append(move)
    return moves


def write(root: Path, moves: list[Move]) -> None:
    """Write the planned versions; an added peer goes into sorted `dependencies`."""
    if not moves:
        return
    path = root / PACKAGE_JSON
    document = DocumentUtils.read(path)
    for move in moves:
        section = next(
            (
                name
                for name in NODE_DEPENDENCY_FIELDS
                if move.name in (document.get(name) or {})
            ),
            "dependencies",
        )
        entries = document.setdefault(section, {})
        entries[move.name] = move.new
        document[section] = dict(sorted(entries.items()))
    DocumentUtils.write(path, document)


def _fetch(url: str) -> str | None:
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.read().decode("utf-8")
    except OSError:
        return None


def release_notes(moves: list[Move]) -> str:
    """Return ngkit's changelog sections the moves cross, or the URL if unavailable."""
    floors = [
        move.old_floor
        for move in moves
        if move.name in NGKIT_PACKAGES and move.old_floor is not None
    ]
    if not floors:
        return ""
    url = f"{NGKIT_RAW}/v{NGKIT_VERSION}/CHANGELOG.md"
    changelog = _fetch(url)
    if changelog is None:
        return f"release notes: {url}"
    return changelog_between(changelog, min(floors, key=versions.key), NGKIT_VERSION)
