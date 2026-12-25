"""Upgrade a repository with the kiln at its new pin."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Any, NoReturn

from rn_forge.cli import Argument
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.runtime.console import console

from rn_forge.kiln import archetypes
from rn_forge.kiln.commands import output
from rn_forge.kiln.commands.reconcile import reconcile
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import CONFIG_PATH, KILN_GIT
from rn_forge.kiln.modules.core import kiln_ref, process, umbrella
from rn_forge.kiln.modules.node import ranges as node_ranges
from rn_forge.kiln.modules.python import bans, ranges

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
    not apply, `task kiln:pin` does. A branch or a tag
    pins its commit and is recorded as `track`; a SHA pins itself and drops
    `track`. `--show`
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
        if kiln_ref.TAG.match(target_ref):
            # An older kiln dispatches a tag by name.
            target_ref, tracked = kiln_ref.target(target_ref, None)
            target_track = tracked or ""
        _apply(root, target_ref, target_track or None, force)
        return

    document = DocumentUtils.read_document(root / CONFIG_PATH)
    table: dict[str, Any] = document.get("kiln") or {}
    new, track = kiln_ref.target(ref, table.get("track"))
    rc = process.run(
        "kiln-upgrade",
        "uvx",
        "--from",
        f"rn-forge-kiln @ {KILN_GIT}@{new}",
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
    # kiln's own uvx holds the uv cache shared; a prune would wait on it forever.
    return process.run(
        f"task-{verb}",
        "task",
        verb,
        cwd=root,
        check=False,
        capture_output=False,
        env={**os.environ, "KILN_SKIP_PRUNE": "1"},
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


def _pin(
    root: Path,
    target_ref: str,
    target_track: str | None,
    footprint: cycle.Footprint,
) -> str:
    """Hold the config, move the `[kiln]` pin, and return the previous ref."""
    footprint.add({Path(CONFIG_PATH)})
    return kiln_ref.write_pin(root / CONFIG_PATH, target_ref, target_track)


def _plan_moves(
    root: Path, config: KilnConfig, footprint: cycle.Footprint
) -> tuple[list[ranges.Move], list[node_ranges.Move]]:
    """Plan the Python and node range moves, and hold their files and locks."""
    moves = ranges.plan(config, root)
    node_moves = node_ranges.plan(root)
    footprint.add(
        {Path(move.path) for move in [*moves, *node_moves]}
        | {Path("pyproject.toml"), Path("uv.lock"), Path("pnpm-lock.yaml")}
    )
    return moves, node_moves


def _write_moves(
    root: Path,
    config: KilnConfig,
    moves: list[ranges.Move],
    node_moves: list[node_ranges.Move],
    footprint: cycle.Footprint,
) -> None:
    """Report and write the range moves, then the bans and the node lock."""
    for move in moves:
        breaking = " (breaking range)" if move.breaking else ""
        console.info("{}: {} → {}{}", move.path, move.old, move.new, breaking)
    for move in node_moves:
        breaking = " (breaking range)" if move.breaking else ""
        old = move.old or "(added)"
        console.info("{} {}: {} → {}{}", move.path, move.name, old, move.new, breaking)
    ranges.write(root, moves)
    # A raised floor makes more of the replacement map apply.
    footprint.add(bans.reconcile(root, config, write=False))
    bans.reconcile(root, config)
    node_ranges.write(root, node_moves)
    if node_moves:
        _lock_node(root)


def _print_release_notes(
    moves: list[ranges.Move], node_moves: list[node_ranges.Move]
) -> None:
    for move in moves:
        console.info("{}:", move.name)
        console.print(ranges.release_notes(move), markup=False)
    if notes := node_ranges.release_notes(node_moves):
        console.info("ngkit:")
        console.print(notes, markup=False)


def _gate(root: Path) -> str:
    """Run the upgraded repository's gate; the verb that failed, or `""`."""
    # `task format` re-wraps what the epic relink lengthened before the gate.
    for verb in ("setup", "format", "validate"):
        if _task(root, verb):
            return verb
    return ""


def _roll_back(root: Path, footprint: cycle.Footprint, verb: str) -> NoReturn:
    """Undo an upgrade whose gate failed at *verb*, and report it."""
    footprint.restore()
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


def _apply(root: Path, target_ref: str, target_track: str | None, force: bool) -> None:
    if _status(root):
        raise AppException(
            "upgrade.dirty: the working tree has uncommitted or untracked changes "
            "— commit or stash them, so a failed upgrade can be restored"
        )

    footprint = cycle.Footprint(root)
    old = _pin(root, target_ref, target_track, footprint)
    try:
        config = ConfigManager().load(root, allow_schema_upgrade=True)
        moves, node_moves = _plan_moves(root, config, footprint)
        reconciled = reconcile(root, config, footprint=footprint, prune=False)
        console.info("kiln ref {} → {}", old, target_ref)
        rows = output.change_rows(reconciled.result.changes)
        output.emit_rows({"root": str(root), "artifacts": rows}, rows)
        _write_moves(root, config, moves, node_moves, footprint)
    except BaseException:
        footprint.restore()
        raise

    # The tree was clean before the apply, so a clean tree now means nothing
    # changed and the committed state has already been validated.
    if not _status(root):
        console.info("already up to date at {}; nothing to validate", target_ref)
        cycle.prune_backups(root)
        return

    _print_release_notes(moves, node_moves)
    verb = _gate(root)
    if not verb:
        cycle.prune_backups(root)
        return
    if force:
        raise AppException(
            "upgrade.kept: task {} failed; the upgrade is kept because of --force "
            "— fix what it reports",
            verb,
        )
    _roll_back(root, footprint, verb)
