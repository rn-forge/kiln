"""Upgrade a repository with the kiln at its new pin."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from rn_forge.cli import Argument
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.runtime.console import console

from rn_forge.kiln import archetypes
from rn_forge.kiln.commands import output
from rn_forge.kiln.commands.finalize import finalizer
from rn_forge.kiln.config import CONFIG_PATH
from rn_forge.kiln.modules.core import cycle, kiln_ref, process, umbrella
from rn_forge.kiln.modules.core.config.manager import ConfigManager
from rn_forge.kiln.modules.docs.work.ranges import migrate_epic_ranges
from rn_forge.kiln.modules.node import ranges as node_ranges
from rn_forge.kiln.modules.python import ranges

__all__ = ["upgrade"]


def upgrade(
    ref: Annotated[
        str, Argument(help="A branch, tag or SHA of kiln; none follows `track`.")
    ] = "",
    pin_only: bool = False,
    show: bool = False,
    force: bool = False,
    target_ref: str = "",
    target_track: str = "",
) -> None:
    """`kiln upgrade`: pin kiln to a ref, re-resolve the config, apply, and validate.

    The config is re-resolved against the new kiln's defaults, with hand-edited
    keys kept as overrides. With no ref, follow the current tracking branch. A
    failed gate restores the previous pin, files and locks unless `--force`
    keeps the applied upgrade.
    `--pin-only` moves only the `[kiln]` pin and writes nothing else; it does
    not apply, `task kiln:pin` does. A branch pins its newest commit and is
    recorded as `track`; a tag or SHA pins itself and drops `track`. `--show`
    prints the current pinned `ref` and writes nothing. The launcher sets the
    internal options `--target-ref` and `--target-track`.

    Raises:
        AppException: `--show` comes with a ref, `--pin-only` or `--force`; or
            the ref is not a branch or tag at kiln's remote.
    """
    if show and (ref or pin_only or force):
        raise AppException(
            "upgrade.show-alone: --show takes no ref, --pin-only or --force"
        )
    root = umbrella.find_root(Path.cwd())
    if show or pin_only:
        path = root / CONFIG_PATH
        pinned: dict[str, Any] = DocumentUtils.read_document(path).get("kiln") or {}
        if show:
            console.print(pinned.get("ref", archetypes.KILN_REF))
            return
        new, track = kiln_ref.target(ref, pinned.get("track"))
        old = kiln_ref.write_pin(path, new, track)
        console.info("kiln ref {} \u2192 {}", old, new)
        return
    if target_ref:
        _apply(root, target_ref, target_track or None, force)
        return

    document = DocumentUtils.read_document(root / CONFIG_PATH)
    table: dict[str, Any] = document.get("kiln") or {}
    new, track = kiln_ref.target(ref, table.get("track"))
    rc = process.run(
        "kiln-upgrade",
        "uvx",
        "--from",
        f"rn-forge-kiln @ {archetypes.KILN_GIT}@{new}",
        "kiln",
        "repo-upgrade",
        "--target-ref",
        new,
        *(("--target-track", track) if track else ()),
        *(("--force",) if force else ()),
        cwd=root,
        check=False,
        capture_output=False,
    ).return_code
    if rc:
        raise AppException("upgrade.target-failed: the kiln at {} exited {}", new, rc)


def _status(root: Path) -> list[str]:
    status = process.run(
        "git-status", "git", "status", "--porcelain", "--untracked-files=all", cwd=root
    ).stdout
    return (status or "").splitlines()


def _task(root: Path, verb: str) -> int:
    return process.run(
        f"task-{verb}", "task", verb, cwd=root, check=False, capture_output=False
    ).return_code


def _lock_node(root: Path) -> None:
    # `task setup` installs with a frozen lockfile, so the moved ranges are
    # locked here first.
    rc = process.run(
        "pnpm-lock",
        "pnpm",
        "install",
        "--lockfile-only",
        cwd=root,
        check=False,
        capture_output=False,
    ).return_code
    if rc:
        raise AppException(
            "upgrade.node-lock: pnpm install --lockfile-only exited {}", rc
        )


def _apply(root: Path, target_ref: str, target_track: str | None, force: bool) -> None:
    if _status(root):
        raise AppException(
            "upgrade.dirty: the working tree has uncommitted or untracked changes "
            "— commit or stash them, so a failed upgrade can be restored"
        )

    pinned = cycle.Footprint(root, {CONFIG_PATH})
    old = kiln_ref.write_pin(root / CONFIG_PATH, target_ref, target_track)
    footprint = None
    epics = None
    try:
        resolution = ConfigManager().reresolve(root, allow_schema_upgrade=True)
        for path in resolution.overrides:
            console.info("override {}", path)
        if resolution.config.docs_profile == "mkdocs":
            epics = _migrate_epics(root)
        prepared = cycle.prepare(
            root,
            config=resolution.config,
            provenance=resolution.provenance_metadata(),
        )
        prepared.plan.check()
        moves = ranges.plan(prepared.config, root)
        node_moves = node_ranges.plan(root)
        footprint = cycle.Footprint(
            root,
            prepared.write_paths()
            | {Path(move.path) for move in [*moves, *node_moves]}
            | {Path("uv.lock"), Path("pnpm-lock.yaml")},
        )
        console.info("kiln ref {} → {}", old, target_ref)
        rows = output.change_rows(prepared.plan.changes)
        output.emit_rows({"root": str(root), "artifacts": rows}, rows)
        for move in moves:
            breaking = " (breaking range)" if move.breaking else ""
            console.info("{}: {} → {}{}", move.path, move.old, move.new, breaking)
        for move in node_moves:
            breaking = " (breaking range)" if move.breaking else ""
            old = move.old or "(added)"
            console.info(
                "{} {}: {} → {}{}", move.path, move.package, old, move.new, breaking
            )

        cycle.execute(
            root,
            prepared,
            finalize=finalizer(root, prepared.config),
            post=lambda: output.fail_on_errors(root),
        )
        ranges.write(root, moves)
        node_ranges.write(root, node_moves)
        if node_moves:
            _lock_node(root)
    except BaseException:
        if footprint is not None:
            footprint.restore()
        if epics is not None:
            epics.restore()
        pinned.restore()
        raise

    for move in moves:
        console.info("{}:", move.distribution)
        console.print(ranges.release_notes(move), markup=False)
    if notes := node_ranges.release_notes(node_moves):
        console.info("ngkit:")
        console.print(notes, markup=False)

    for verb in ("setup", "validate"):
        if _task(root, verb):
            break
    else:
        return

    if force:
        raise AppException(
            "upgrade.kept: task {} failed; the upgrade is kept because of --force "
            "— fix what it reports",
            verb,
        )

    footprint.restore()
    if epics is not None:
        epics.restore()
    pinned.restore()
    recovery = (
        "; recovery task setup also failed — run it again"
        if _task(root, "setup")
        else ""
    )
    paths = ", ".join(line[3:] for line in _status(root))
    residual = f"; still changed: {paths}" if paths else ""
    raise AppException(
        "upgrade.failed: task {} failed; the previous pin, files and locks "
        "are restored{}{}",
        verb,
        recovery,
        residual,
    )


def _migrate_epics(root: Path) -> cycle.Footprint:
    """Move flat epic folders into their ranges, as `kiln apply` does.

    Returns:
        The footprint that undoes the move: the epics tree and every file
        outside it that the move relinks.
    """
    planned = migrate_epic_ranges(root, dry_run=True)
    epics = cycle.Footprint(
        root, {Path("docs/specs/epics"), *map(Path, planned.relinked)}
    )
    migration = migrate_epic_ranges(root)
    for move in migration.moves:
        console.info("moved {} -> {}", move.old, move.new)
    if migration.moves:
        console.info("relinked {} file(s)", len(migration.relinked))
    return epics
