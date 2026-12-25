"""The `dev` tools every archetype carries, and how a requirement names its distribution."""

from __future__ import annotations

import re

from packaging.utils import canonicalize_name

__all__ = [
    "CORE_TOOLS",
    "REQUIREMENT_NAME",
    "distribution",
]

CORE_TOOLS = ["google-yamlfmt>=0.21.0", "taplo>=0.9"]
"""The `dev` tools `task format` and `task lint` run for every archetype."""

# A PEP 508 requirement's distribution name: everything before the first extra,
# specifier, marker or whitespace. `rn-forge-django[codegen]>=0.2` → `rn-forge-django`.
REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def distribution(requirement: str) -> str:
    """The normalized distribution name a PEP 508 requirement names."""
    match = REQUIREMENT_NAME.match(requirement)
    return canonicalize_name(match.group(1)) if match else ""
