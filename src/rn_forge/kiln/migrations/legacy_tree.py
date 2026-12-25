"""Refuse a kiln tree left by kiln's retired predecessor.

A `.rn-forge/kiln/` tree, or `$RNF_HOME/kiln/`, that declares no
`schema_version` belongs to the predecessor and is not converted: the owner
removes it. Every repository that ran the predecessor needed this.

Remove it once every adopter's `state.json` lists `legacy_tree`.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.documents import DocumentError, DocumentUtils

from rn_forge.kiln.constants import STATE_PATH, UMBRELLA
from rn_forge.kiln.migrations.base import Context, Migrated, Writes
from rn_forge.kiln.modules.core import cycle

__all__ = ["LEGACY_CODE", "migrate", "writes"]

LEGACY_CODE = "legacy.kiln-state"


def writes(context: Context) -> Writes:
    """Nothing: :func:`migrate` only refuses."""
    return Writes()


def migrate(context: Context) -> Migrated:
    """Refuse a legacy tree under the repository or `$RNF_HOME`.

    Raises:
        CycleRefused: A legacy kiln tree is present.
    """
    refused = _legacy(context.root / UMBRELLA, context.home / "kiln")
    if refused:
        raise cycle.CycleRefused(refused)
    return Migrated()


def _legacy(*trees: Path) -> list[Finding]:
    return [
        Finding(
            LEGACY_CODE,
            Severity.ERROR,
            "a kiln tree without schema_version belongs to kiln's retired "
            "predecessor — remove it, then run kiln again",
            path=str(tree),
        )
        for tree in trees
        if tree.is_dir() and any(tree.iterdir()) and not _declares_schema_version(tree)
    ]


def _declares_schema_version(tree: Path) -> bool:
    config = tree / "config.toml"
    state = tree / STATE_PATH.name
    try:
        if config.is_file() and "schema_version" in DocumentUtils.read(config):
            return True
        if state.is_file() and "schema_version" in DocumentUtils.read(state):
            return True
    except DocumentError:
        return False
    return False
