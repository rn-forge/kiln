"""Plan, write and describe upgrades to ngkit packages and their peer floors."""

from __future__ import annotations

import re
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.modules.node.angular import (
    NGKIT_PACKAGES,
    NGKIT_PEER_FLOORS,
    NGKIT_RANGE,
    NGKIT_VERSION,
)

__all__ = ["PACKAGE_JSON", "Move", "plan", "release_notes", "write"]

PACKAGE_JSON = "package.json"
"""The root `package.json` that holds the application's dependencies."""

_SECTIONS = ("dependencies", "devDependencies")
_TARBALL = re.compile(
    r"^https://github\.com/rn-forge/ngkit/releases/download/v(\d+\.\d+\.\d+)/"
)
_PLAIN = re.compile(r"^([~^]?)(\d+\.\d+\.\d+)$")
_RELEASE = re.compile(r"^## (\d+\.\d+\.\d+)")


@dataclass(frozen=True)
class Move:
    """A dependency that moves to kiln's ngkit release, or a peer floor.

    `old` is `None` when the peer is missing and is added.
    """

    path: str
    package: str
    old: str | None
    new: str
    old_floor: str | None
    breaking: bool


def _dependencies(document: Mapping[str, Any]) -> dict[str, str]:
    found: dict[str, str] = {}
    for section in _SECTIONS:
        for name, spec in DictUtils.get_mapping(document, section).items():
            found[name] = str(spec)
    return found


def _ngkit(package: str, spec: str) -> Move | None:
    tarball = _TARBALL.match(spec)
    if tarball:
        old = tarball.group(1)
    else:
        plain = _PLAIN.match(spec)
        if plain is None:
            return None
        old = plain.group(2)
        if archetypes.version_key(old) >= archetypes.version_key(NGKIT_VERSION):
            return None
    breaking = archetypes.ceiling(old) != archetypes.ceiling(NGKIT_VERSION)
    return Move(PACKAGE_JSON, package, spec, NGKIT_RANGE, old, breaking)


def _peer(package: str, spec: str | None, floor: str) -> Move | None:
    if spec is None:
        return Move(PACKAGE_JSON, package, None, f"^{floor}", None, False)
    match = _PLAIN.match(spec)
    if match is None:
        return None
    operator, old = match.groups()
    if archetypes.version_key(old) >= archetypes.version_key(floor):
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
            (name for name in _SECTIONS if move.package in (document.get(name) or {})),
            "dependencies",
        )
        entries = document.setdefault(section, {})
        entries[move.package] = move.new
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
        archetypes.version_key(move.old_floor)
        for move in moves
        if move.package in NGKIT_PACKAGES and move.old_floor is not None
    ]
    if not floors:
        return ""
    url = f"https://raw.githubusercontent.com/rn-forge/ngkit/v{NGKIT_VERSION}/CHANGELOG.md"
    changelog = _fetch(url)
    if changelog is None:
        return f"release notes: {url}"

    old, new = min(floors), archetypes.version_key(NGKIT_VERSION)
    sections: list[str] = []
    for section in re.split(r"(?m)(?=^## )", changelog):
        heading = _RELEASE.match(section)
        if heading and old < archetypes.version_key(heading.group(1)) <= new:
            sections.append(section.rstrip())
    return "\n\n".join(sections)
