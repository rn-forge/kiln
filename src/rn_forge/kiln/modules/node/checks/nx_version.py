"""`nx-version` — a node-lib's Nx is not behind the one kiln pins.

kiln does not run `nx migrate`: it edits the repository's own code. The check
says when the migrate is due.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.documents import JsonUtils

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import NODE_DEPENDENCY_FIELDS, ArchetypeName
from rn_forge.kiln.modules.node.angular import NX_VERSION
from rn_forge.kiln.utils import versions

__all__ = ["CODE", "NAME", "check"]

NAME = "nx-version"
CODE = "node"


def check(config: KilnConfig, root: Path) -> list[Finding]:
    """Report a root `package.json` whose `nx` is below kiln's `NX_VERSION`."""
    path = root / "package.json"
    if config.archetype != ArchetypeName.NODE_LIB or not path.is_file():
        return []
    manifest = JsonUtils.load(path.read_text(encoding="utf-8"))
    found = next(
        (
            nx
            for section in reversed(NODE_DEPENDENCY_FIELDS)
            if isinstance(nx := manifest.get(section, {}).get("nx"), str)
        ),
        "",
    )
    current = versions.npm_range(found)
    pinned = versions.npm_range(NX_VERSION)
    if (
        current is None
        or pinned is None
        or versions.key(current[1]) >= versions.key(pinned[1])
    ):
        return []
    return [
        Finding(
            f"{CODE}.nx-behind",
            Severity.ERROR,
            f"nx {current[1]} is below kiln's {NX_VERSION}; run "
            f"`pnpm exec nx migrate {NX_VERSION}` and its migrations",
            path="package.json",
        )
    ]
