"""`kiln apply`: reconcile the current repository's rendered artifacts."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from pathlib import Path

from rn_forge.cli import CliOptions
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import Action, ApplyResult
from rn_forge.commons.lang.types import JsonValue
from rn_forge.commons.runtime.console import console
from rn_forge.tooling.cli.approval import approve_blocking

from rn_forge.kiln.commands import ask, output
from rn_forge.kiln.commands.finalize import finalizer
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.core import cycle, umbrella
from rn_forge.kiln.modules.core.checks import pin
from rn_forge.kiln.modules.docs.work.ranges import RangeMigration, migrate_epic_ranges

__all__ = ["Reconciled", "apply", "reconcile"]


def apply(
    force: list[str] | None = None,
    force_all: bool = False,
    dry_run: bool = False,
    json: bool = False,
) -> None:
    """Reconcile the current repository's rendered artifacts.

    On a terminal, asks about each blocking change: `y`, `n`, `a` for this one
    and all the rest, or `d` for the diff first. A declined change is left
    alone and the rest is written. `--force-all` approves every blocking change
    and prints each one; `--force <path>` approves one, for scripts and agents.
    Rewrites `config.toml` as kiln renders it, then runs `kiln doctor`'s
    ownership checks.

    Args:
        force: Approve one blocking change by path; for scripts and agents.
            Repeatable.
        force_all: Approve every blocking change, printing each one.
        dry_run: Classify and report, write nothing.
        json: Emit JSON instead of text.

    Raises:
        AppException: A `--force` value names no reported or no blocking
            change, a blocking change is left unapproved, the config's
            `[kiln] ref` pins a kiln other than the running one, or a check
            after the apply reports an error.
    """
    CliOptions.current(json_output=json).apply()
    root = umbrella.find_root(Path.cwd())
    force_values = tuple(force or ())

    _refuse_other_kiln(root)
    config = KilnConfig.load(root)
    reconciled = reconcile(
        root,
        config,
        force=force_values,
        force_all=force_all,
        ask=ask.interactive(yes=False, json=json) and not dry_run,
        dry_run=dry_run,
    )
    migration = reconciled.migration
    rows = output.change_rows(reconciled.result.changes)
    output.emit_rows(
        {
            "root": str(root),
            "artifacts": rows,
            "moves": [{"old": m.old, "new": m.new} for m in migration.moves],
            "relinked": list(migration.relinked),
        },
        rows,
    )


@dataclasses.dataclass(frozen=True)
class Reconciled:
    """What one reconcile did: the prepared plan, the epic moves and the result."""

    prepared: cycle.Prepared
    migration: RangeMigration
    result: ApplyResult


def reconcile(
    root: Path,
    config: KilnConfig,
    *,
    provenance: Mapping[str, JsonValue] | None = None,
    force: tuple[str, ...] = (),
    force_all: bool = False,
    ask: bool = False,
    dry_run: bool = False,
    protect: Callable[[set[Path]], None] | None = None,
) -> Reconciled:
    """Move epic folders, prepare, approve, execute and run the checks.

    Args:
        root: The repository root.
        config: The configuration to render.
        provenance: Where each config value came from, recorded in the state.
        force: Blocking changes approved by path.
        force_all: Approve every blocking change.
        ask: Ask about each blocking change.
        dry_run: Classify and report, write nothing.
        protect: Called with the paths the step is about to write, before it
            writes them, so the caller can snapshot them for recovery.

    Returns:
        The prepared plan, the epic moves and the result.

    Raises:
        AppException: A blocking change is left unapproved, or a check after
            the apply reports an error.
    """
    if config.docs_profile == "mkdocs":
        if protect is not None:
            planned = migrate_epic_ranges(root, dry_run=True)
            protect({Path("docs/specs/epics"), *map(Path, planned.relinked)})
        migration = migrate_epic_ranges(root, dry_run=dry_run)
    else:
        migration = RangeMigration((), ())
    for move in migration.moves:
        console.info("moved {} -> {}", move.old, move.new)
    if migration.moves:
        console.info("relinked {} file(s)", len(migration.relinked))
    prepared = cycle.prepare(root, config=config, force=force, provenance=provenance)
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
    )
    return Reconciled(prepared, migration, result)


def _refuse_other_kiln(root: Path) -> None:
    """Refuse to render when `[kiln] ref` pins a kiln other than the running one."""
    config = KilnConfig.load(root)
    for finding in pin.check(config, root):
        if finding.code == pin.MISMATCH:
            assert config.kiln_pin is not None
            raise AppException(
                "{}: {} — run `task kiln:pin -- {}` to render with the kiln it pins",
                finding.code,
                finding.message,
                config.kiln_pin.ref,
            )
