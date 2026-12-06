"""The replacement map pykit's packages ship as `replaces.toml`.

Each entry names a stdlib or third-party call and the rn-forge function that
replaces it, with the release that first shipped it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from importlib.resources import files

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln import archetypes

__all__ = ["PACKAGES", "Replacement", "applicable", "load_map"]

SCHEMA = 1

PACKAGES = (
    ("rn-forge-commons", "rn_forge.commons"),
    ("rn-forge-cli", "rn_forge.cli"),
    ("rn-forge-tooling", "rn_forge.tooling"),
)
"""Each rn-forge distribution that may ship a map, with its import root."""


@dataclass(frozen=True, slots=True)
class Replacement:
    """One banned call and what to use instead."""

    name: str
    use: str
    since: str
    distribution: str | None
    package: str


def _text(entry: Mapping[str, object], key: str) -> str | None:
    value = entry.get(key)
    return value if isinstance(value, str) else None


def load_map() -> tuple[Replacement, ...]:
    """Every entry of each installed package's `replaces.toml`, first name wins."""
    found: dict[str, Replacement] = {}
    for package, root in PACKAGES:
        try:
            resource = files(root).joinpath("replaces.toml")
        except ModuleNotFoundError:
            continue
        document = DocumentUtils.read(resource, missing_ok=True)
        if not document:
            continue
        if document.get("schema") != SCHEMA:
            raise ValueError(
                f"{package}: replaces.toml schema {document.get('schema')!r} is not 1"
            )
        for raw in DictUtils.get_list(document, "replace"):
            entry = DictUtils.as_mapping(raw)
            name, use, since = (_text(entry, k) for k in ("name", "use", "since"))
            if name is None or use is None or since is None or name in found:
                continue
            found[name] = Replacement(
                name, use, since, _text(entry, "distribution"), package
            )
    return tuple(found.values())


def applicable(
    entries: Iterable[Replacement], floors: Mapping[str, str]
) -> tuple[Replacement, ...]:
    """The entries whose release the declared floors already include."""
    return tuple(
        entry
        for entry in entries
        if entry.package in floors
        and archetypes.version_key(entry.since)
        <= archetypes.version_key(floors[entry.package])
    )
