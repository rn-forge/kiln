"""The reconcile step `kiln apply` and `kiln upgrade` share."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path

from rn_forge.commons.generation import Action, ApplyResult
from rn_forge.commons.runtime.console import console
from rn_forge.tooling.cli.approval import approve_blocking

from rn_forge.kiln import migrations
from rn_forge.kiln.commands import output
from rn_forge.kiln.commands.finalize import finalizer
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.core import cycle

__all__ = ["Reconciled", "reconcile"]


@dataclasses.dataclass(frozen=True)
class Reconciled:
    """What one reconcile did: the prepared plan, the epic moves and the result."""

    prepared: cycle.Prepared
    migration: migrations.Migrated
    result: ApplyResult


def reconcile(
    root: Path,
    config: KilnConfig,
    *,
    force: tuple[str, ...] = (),
    force_all: bool = False,
    ask: bool = False,
    dry_run: bool = False,
    protect: Callable[[set[Path]], None] | None = None,
    prune: bool = True,
) -> Reconciled:
    """Run the migrations, prepare, approve, execute and run the checks.

    Args:
        root: The repository root.
        config: The configuration to render.
        force: Blocking changes approved by path.
        force_all: Approve every blocking change.
        ask: Ask about each blocking change.
        dry_run: Classify and report, write nothing.
        protect: Called with the paths the step is about to write, before it
            writes them, so the caller can snapshot them for recovery.
        prune: Prune old backups after a successful apply; false when the caller
            can still roll it back.

    Returns:
        The prepared plan, the epic moves and the result.

    Raises:
        AppException: A blocking change is left unapproved, or a check after
            the apply reports an error.
    """
    migration = migrations.run(root, config, dry_run=dry_run, protect=protect)
    for move in migration.moves:
        console.info("moved {} -> {}", move.old, move.new)
    if migration.moves:
        console.info("relinked {} file(s)", len(migration.relinked))
    for path in migration.commented:
        console.info("commented {} (kiln's default)", path)
    config = migration.config or config
    prepared = cycle.prepare(root, config=config, force=force)
    prepared = dataclasses.replace(
        prepared,
        plan=approve_blocking(
            root, prepared.plan, force=force, force_all=force_all, ask=ask
        ),
    )
    if protect is not None:
        protect(prepared.write_paths())
    kept = frozenset(
        change.path for change in prepared.plan.changes if change.action is Action.KEEP
    )
    result = cycle.execute(
        root,
        prepared,
        dry_run=dry_run,
        finalize=finalizer(root, prepared.config),
        post=lambda: output.fail_on_errors(root, keep=kept),
        prune=prune,
    )
    return Reconciled(prepared, migration, result)
