"""The reconcile step `kiln apply` and `kiln upgrade` share."""

from __future__ import annotations

import dataclasses
import functools
import shutil
import tempfile
from pathlib import Path

from rn_forge.commons.generation import Action, ApplyResult
from rn_forge.commons.runtime.console import console
from rn_forge.tooling.cli.approval import approve_blocking

from rn_forge.kiln.commands import output
from rn_forge.kiln.commands.finalize import finalizer
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.migrations import runner
from rn_forge.kiln.migrations.base import Migrated

__all__ = ["Reconciled", "reconcile"]

_NOT_COPIED = (
    ".venv",
    "node_modules",
    ".nx",
    ".uv-cache",
    ".ruff_cache",
    ".pytest_cache",
    ".import_linter_cache",
    "__pycache__",
    "fsmonitor--daemon.ipc",
)
"""Names a dry run's copy of the repository leaves out: environments, caches
and git's monitor socket, which planning reads none of."""


@dataclasses.dataclass(frozen=True)
class Reconciled:
    """What one reconcile did: the prepared plan, the epic moves and the result."""

    prepared: cycle.Prepared
    migration: Migrated
    result: ApplyResult


def reconcile(
    root: Path,
    config: KilnConfig,
    *,
    force: tuple[str, ...] = (),
    force_all: bool = False,
    ask: bool = False,
    dry_run: bool = False,
    footprint: cycle.Footprint | None = None,
    prune: bool = True,
) -> Reconciled:
    """Run the migrations, prepare, approve, execute and run the checks.

    A dry run with a migration pending plans against a temporary copy of the
    repository, migrated; `prepared` then refers to that deleted copy.

    Args:
        root: The repository root.
        config: The configuration to render.
        force: Blocking changes approved by path.
        force_all: Approve every blocking change.
        ask: Ask about each blocking change.
        dry_run: Classify and report, write nothing.
        footprint: A caller's footprint to add to; a failure restores it.
        prune: Prune old backups after a successful apply; false when the caller
            can still roll it back.

    Returns:
        The prepared plan, the epic moves and the result.

    Raises:
        AppException: A blocking change is left unapproved, or a check after
            the apply reports an error.
    """
    held = footprint if footprint is not None else cycle.Footprint(root)
    try:
        migration = runner.run(root, config, dry_run=dry_run, footprint=held)
        render = functools.partial(
            _render,
            force=force,
            force_all=force_all,
            ask=ask,
            dry_run=dry_run,
            footprint=held,
            prune=prune,
        )
        if not (dry_run and migration.written):
            return render(root, config, migration)
        with tempfile.TemporaryDirectory(prefix="kiln-dry-run-") as scratch:
            # The same folder name, in case anything renders from it.
            copy = Path(scratch) / root.name
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(*_NOT_COPIED),
                ignore_dangling_symlinks=True,
            )
            return render(copy, config, runner.run(copy, config))
    except BaseException:
        held.restore()
        raise


def _render(
    root: Path,
    config: KilnConfig,
    migration: Migrated,
    *,
    force: tuple[str, ...],
    force_all: bool,
    ask: bool,
    dry_run: bool,
    footprint: cycle.Footprint,
    prune: bool,
) -> Reconciled:
    """Report *migration*, then prepare, approve, execute and check *root*."""
    for move in migration.moves:
        console.info("moved {} -> {}", move.old, move.new)
    if migration.moves:
        console.info("relinked {} file(s)", len(migration.relinked))
    for path in migration.commented:
        console.info("commented {} (kiln's default)", path)
    config = migration.config or config
    prepared = cycle.prepare(root, config=config, force=force, taken=runner.IDS)
    prepared = dataclasses.replace(
        prepared,
        plan=approve_blocking(
            root, prepared.plan, force=force, force_all=force_all, ask=ask
        ),
    )
    kept = frozenset(
        change.path for change in prepared.plan.changes if change.action is Action.KEEP
    )
    result = cycle.execute(
        root,
        prepared,
        dry_run=dry_run,
        finalize=finalizer(root, prepared.config, footprint),
        post=lambda: output.fail_on_errors(root, keep=kept),
        prune=prune,
        footprint=footprint,
    )
    return Reconciled(prepared, migration, result)
