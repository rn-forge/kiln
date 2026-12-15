"""The tool dependencies the root `pyproject.toml` carries, gathered from the modules."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from packaging.utils import canonicalize_name

if TYPE_CHECKING:
    from rn_forge.kiln.config import KilnConfig

__all__ = ["CORE_TOOLS", "REQUIREMENT_NAME", "distribution", "root_groups"]

CORE_TOOLS = ["google-yamlfmt>=0.21.0", "taplo>=0.9"]
"""The `dev` tools `task format` and `task lint` run for every archetype."""

# A PEP 508 requirement's distribution name: everything before the first extra,
# specifier, marker or whitespace. `rn-forge-django[codegen]>=0.2` → `rn-forge-django`.
REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def distribution(requirement: str) -> str:
    """The normalized distribution name a PEP 508 requirement names."""
    match = REQUIREMENT_NAME.match(requirement)
    return canonicalize_name(match.group(1)) if match else ""


def root_groups(config: KilnConfig) -> dict[str, list[str]]:
    """The root `pyproject.toml`'s dependency groups: every enabled module's contribution, merged and sorted."""
    # Imported here: the registry imports every module, which may import this one.
    from rn_forge.kiln import archetypes
    from rn_forge.kiln.modules.registry import builtin

    groups: dict[str, list[str]] = {"dev": [], "docs": []}
    for module in builtin().for_archetype(archetypes.load(config.archetype)):
        for group, entries in module.tool_dependencies(config).items():
            groups.setdefault(group, []).extend(entries)
    return {
        group: sorted(dict.fromkeys(entries), key=distribution)
        for group, entries in groups.items()
    }
