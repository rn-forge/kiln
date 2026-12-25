"""The root `pyproject.toml`'s dependency groups, gathered from the modules."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.composition.registry import builtin
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.core import gitignore
from rn_forge.kiln.modules.core.tooling import distribution
from rn_forge.kiln.modules.core.versions import PYTHON_VERSION

__all__ = ["root_groups", "write_root"]


def root_groups(config: KilnConfig) -> dict[str, list[str]]:
    """The root `pyproject.toml`'s dependency groups: every enabled module's contribution, merged and sorted."""
    groups: dict[str, list[str]] = {"dev": [], "docs": []}
    for module in builtin().for_archetype(archetypes.load(config.archetype)):
        for group, entries in module.tool_dependencies(config).items():
            groups.setdefault(group, []).extend(entries)
    return {
        group: sorted(dict.fromkeys(entries), key=distribution)
        for group, entries in groups.items()
    }


def write_root(root: Path, config: KilnConfig) -> None:
    """Write the root tooling `pyproject.toml`, `.python-version` and uv's ignore block for an archetype with no Python product."""
    groups = root_groups(config)
    document = {
        "tool": {"uv": {"no-sources": True}},
        "dependency-groups": {"dev": groups["dev"], "docs": groups["docs"]},
    }
    (root / "pyproject.toml").write_text(
        DocumentUtils.dumps(document, ConfigFormat.TOML, multiline_arrays=True),
        encoding="utf-8",
    )
    (root / ".python-version").write_text(f"{PYTHON_VERSION}\n", encoding="utf-8")
    gitignore.append(root, gitignore.uv_gitignore(), "uv")
