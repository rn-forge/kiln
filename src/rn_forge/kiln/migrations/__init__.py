"""Every repository migration kiln still carries, run in order before planning.

A migration converts a repository left by an older kiln into what this kiln
expects. Each lives in its own module, says when it can be removed, and exposes
`writes(context)` and `migrate(context)`; `run` is the one hook `kiln apply` and `kiln upgrade` call.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

from rn_forge.tooling.install.home import rnf_home

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.migrations import (
    block_entries,
    derived_fences,
    epic_ranges,
    flat_archetype,
    legacy_tree,
    lifecycle_flag,
    no_package_tooling,
    release_ranges,
    sparse_config,
    unused_keys,
)
from rn_forge.kiln.migrations.base import Context, Migrated, Move
from rn_forge.kiln.modules.core import cycle

__all__ = [
    "DOCUMENT_CONVERSIONS",
    "IDS",
    "MIGRATIONS",
    "Migrated",
    "Move",
    "convert",
    "run",
]

MIGRATIONS: tuple[ModuleType, ...] = (
    legacy_tree,
    epic_ranges,
    release_ranges,
    derived_fences,
    block_entries,
    sparse_config,
    no_package_tooling,
)

DOCUMENT_CONVERSIONS: tuple[ModuleType, ...] = (
    flat_archetype,
    unused_keys,
    lifecycle_flag,
)

IDS: tuple[str, ...] = tuple(
    sorted(
        module.__name__.rsplit(".", 1)[-1]
        for module in (*MIGRATIONS, *DOCUMENT_CONVERSIONS)
    )
)
"""Every migration's ID, its module name: what `state.json` records as taken."""


def convert(document: Mapping[str, Any]) -> dict[str, Any]:
    """Run every raw-document conversion on *document*, in order, before it is validated."""
    converted = dict(document)
    for conversion in DOCUMENT_CONVERSIONS:
        converted = conversion.convert(converted)
    return converted


def run(
    root: Path,
    config: KilnConfig,
    *,
    home: Path | None = None,
    dry_run: bool = False,
    footprint: cycle.Footprint | None = None,
) -> Migrated:
    """Run every migration in order.

    Args:
        root: The repository root.
        config: The configuration about to be rendered.
        home: `$RNF_HOME`; resolved from the environment by default.
        dry_run: Write nothing; report what would change.
        footprint: Given each migration's paths and moves just before it runs,
            so a failure can put them back; unused in a dry run.

    Returns:
        What the migrations did, merged.

    Raises:
        CycleRefused: A legacy kiln tree is present.
        AppException: A migration cannot proceed.
    """
    context = Context(root, config, home if home is not None else rnf_home(), dry_run)
    done = Migrated()
    for migration in MIGRATIONS:
        if footprint is not None and not dry_run:
            planned = migration.writes(context)
            footprint.add(planned.paths)
            footprint.add_moves((move.old, move.new) for move in planned.moves)
        done = done.merged(migration.migrate(context))
    return done
