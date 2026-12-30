"""Upgrade a repository with the kiln at its new pin."""

from __future__ import annotations

import os
import shlex
import sys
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
from rn_forge.kiln.constants import CONFIG_PATH, KILN_GIT
from rn_forge.kiln.modules.core import kiln_ref, process, umbrella
from rn_forge.kiln.utils import printing

__all__ = ["upgrade"]


def upgrade(
    ref: Annotated[
        str, Argument(help="A branch, tag or SHA of kiln; none follows `track`.")
    ] = "",
    pin_only: bool = False,
    pin_and_apply: bool = False,
    show: bool = False,
    force: bool = False,
    target_ref: str = "",
    target_track: str = "",
) -> None:
    """`kiln upgrade`: pin kiln to a ref, re-resolve the config, apply, and validate.

    The config is re-resolved against the new kiln's defaults, with hand-edited
    keys kept as overrides. With no ref, follow the current tracking branch. A
    failed gate restores the previous pin, files and locks unless `--force`
    keeps the applied upgrade. An interrupted gate, or one that raises, restores
    them with or without `--force`. Before it changes anything, the upgrade warns
    you not to edit the repository until it finishes.
    `--pin-only` moves only the `[kiln]` pin and writes nothing else; it does
    not apply. `--pin-and-apply`, which `task kiln:pin` runs, moves the pin and
    applies with the kiln at that pin; if the apply fails or is interrupted,
    `config.toml` gets back the bytes it had. A branch or a tag
    pins its commit and is recorded as `track`; a SHA pins itself and drops
    `track`. `--show`
    prints the current pinned `ref` and writes nothing. The launcher sets the
    internal options `--target-ref` and `--target-track`.

    With `--json`, the other kiln runs with `--json` too, the repository's
    tasks write their standard output to standard error, and so do the reason
    for a failure and the restore command, so standard output holds only the
    JSON.

    Raises:
        AppException: `--show` comes with a ref, `--pin-only`, `--pin-and-apply`
            or `--force`; `--pin-and-apply` comes with `--pin-only` or
            `--force`; the ref is not a branch or tag at kiln's remote; or the
            apply of `--pin-and-apply` fails.
    """
    try:
        _upgrade(
            ref,
            pin_only=pin_only,
            pin_and_apply=pin_and_apply,
            show=show,
            force=force,
            target_ref=target_ref,
            target_track=target_track,
        )
    except AppException as error:
        # The console prints no error in JSON mode.
        if output.json_mode():
            sys.stderr.write(f"{error.message}\n")
        raise


def _upgrade(
    ref: str,
    *,
    pin_only: bool,
    pin_and_apply: bool,
    show: bool,
    force: bool,
    target_ref: str,
    target_track: str,
) -> None:
    """What `upgrade` does, apart from reporting a failure in JSON mode."""
    if show and (ref or pin_only or pin_and_apply or force):
        raise AppException(
            "upgrade.show-alone: --show takes no ref, --pin-only, "
            "--pin-and-apply or --force"
        )
    if pin_and_apply and (pin_only or force):
        raise AppException(
            "upgrade.pin-and-apply-alone: --pin-and-apply takes no --pin-only "
            "or --force"
        )
    root = umbrella.find_root(Path.cwd())
    if show or pin_only:
        path = root / CONFIG_PATH
        pinned: dict[str, Any] = DocumentUtils.read_document(path).get("kiln") or {}
        if show:
            console.print(pinned.get("ref", archetypes.KILN_REF), markup=False)
            return
        new, track = kiln_ref.target(ref, pinned.get("track"))
        old = kiln_ref.write_pin(path, new, track)
        printing.info("kiln ref {} \u2192 {}", old, new)
        return
    if pin_and_apply:
        _pin_and_apply(root, ref)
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
    rc = _kiln_at(
        root,
        new,
        "repo-upgrade",
        "--target-ref",
        new,
        *(("--target-track", track) if track else ()),
        *(("--force",) if force else ()),
    )
    if rc:
        raise AppException("upgrade.target-failed: the kiln at {} exited {}", new, rc)


def _kiln_at(root: Path, ref: str, *args: str) -> int:
    """Run the kiln at *ref* in *root*, on this terminal, and return its exit code."""
    return process.run(
        f"kiln-{args[0]}",
        "uvx",
        "--from",
        f"rn-forge-kiln @ {KILN_GIT}@{ref}",
        "kiln",
        *(("--json",) if output.json_mode() else ()),
        *args,
        cwd=root,
        check=False,
        capture_output=False,
    ).return_code


def _pin_and_apply(root: Path, ref: str) -> None:
    """Move the pin and apply with the kiln there; put the pin back if that fails."""
    path = root / CONFIG_PATH
    before = path.read_bytes()
    table: dict[str, Any] = DocumentUtils.read_document(path).get("kiln") or {}
    new, track = kiln_ref.target(ref, table.get("track"))
    try:
        old = kiln_ref.write_pin(path, new, track)
        printing.info("kiln ref {} \u2192 {}", old, new)
        rc = _kiln_at(root, new, "apply")
    except BaseException:
        path.write_bytes(before)
        raise
    if rc:
        path.write_bytes(before)
        raise AppException(
            "upgrade.pin-failed: kiln apply at {} exited {}; the pin is back at {}",
            new,
            rc,
            old,
        )


def _status(root: Path) -> tuple[list[str], list[str]]:
    """The changed paths: tracked and untracked."""
    status = process.run(
        "git-status",
        "git",
        "status",
        "--porcelain",
        "-z",
        "--no-renames",
        "--untracked-files=all",
        cwd=root,
    ).stdout
    tracked: list[str] = []
    untracked: list[str] = []
    for entry in filter(None, (status or "").split("\0")):
        (untracked if entry.startswith("??") else tracked).append(entry[3:])
    return tracked, untracked


def _task(root: Path, verb: str) -> int:
    # Standard output is kept for the JSON.
    redirect: dict[str, Any] = {"stdout_to_stderr": True} if output.json_mode() else {}
    # kiln's own uvx holds the uv cache shared; a prune would wait on it forever.
    return process.run(
        f"task-{verb}",
        "task",
        verb,
        cwd=root,
        check=False,
        capture_output=False,
        env={**os.environ, "KILN_SKIP_PRUNE": "1"},
        **redirect,
    ).return_code


def _pin(
    root: Path,
    target_ref: str,
    target_track: str | None,
    footprint: cycle.Footprint,
) -> str:
    """Hold the config, move the `[kiln]` pin, and return the previous ref."""
    footprint.add({Path(CONFIG_PATH)})
    return kiln_ref.write_pin(root / CONFIG_PATH, target_ref, target_track)


def _gate(root: Path) -> str:
    """Run the upgraded repository's gate; the verb that failed, or `""`."""
    # `task format` re-wraps what the epic relink lengthened before the gate.
    for verb in ("setup", "format", "validate"):
        if _task(root, verb):
            return verb
    return ""


def _residual(root: Path) -> str:
    """Print the restore command; describe what is still changed, or `""`."""
    tracked, untracked = _status(root)
    residual = ""
    if tracked:
        command = (
            "git --literal-pathspecs restore --staged --worktree -- "
            f"{shlex.join(tracked)}"
        )
        advice = (
            "If no other session wrote these files, run this from the repository "
            f"root to put them back:\n{command}"
        )
        if output.json_mode():
            sys.stderr.write(f"{advice}\n")
        else:
            console.rich.print(advice, markup=False, soft_wrap=True)
        paths = ", ".join(tracked)
        residual += f"; still changed: {paths} (the command above puts them back)"
    if untracked:
        paths = ", ".join(untracked)
        residual += (
            f"; still untracked: {paths} "
            "(commit, move or delete them before the next upgrade)"
        )
    return residual


def _roll_back(root: Path, footprint: cycle.Footprint, verb: str) -> NoReturn:
    """Undo an upgrade whose gate failed at *verb*, and report it."""
    footprint.restore()
    recovery = (
        "; recovery task setup also failed — run it again"
        if _task(root, "setup")
        else ""
    )
    residual = _residual(root)
    raise AppException(
        "upgrade.failed: task {} failed; the previous pin, files and locks "
        "are restored{}{}",
        verb,
        recovery,
        # In JSON mode the message is written as it is, with no markup to escape.
        residual if output.json_mode() else console.escape(residual),
    )


def _apply(root: Path, target_ref: str, target_track: str | None, force: bool) -> None:
    if any(_status(root)):
        raise AppException(
            "upgrade.dirty: the working tree has uncommitted or untracked changes "
            "— commit or stash them, so a failed upgrade can be restored"
        )

    printing.warning(
        "Do not edit this repository until the upgrade finishes: if it fails, "
        "kiln puts back every file it wrote, and edits to those files are lost."
    )
    footprint = cycle.Footprint(root)
    old = _pin(root, target_ref, target_track, footprint)
    try:
        config = ConfigManager().load(root, allow_schema_upgrade=True)
        # The gate's `task setup` may relock, so a rollback restores the locks.
        footprint.add({Path("pyproject.toml"), Path("uv.lock"), Path("pnpm-lock.yaml")})
        reconciled = reconcile(root, config, footprint=footprint, prune=False)
        printing.info("kiln ref {} → {}", old, target_ref)
        rows = output.change_rows(reconciled.result.changes)
        output.emit_rows({"root": str(root), "artifacts": rows}, rows)
    except BaseException:
        footprint.restore()
        raise

    # The tree was clean before the apply, so a clean tree now means nothing
    # changed and the committed state has already been validated.
    if not any(_status(root)):
        printing.info("already up to date at {}; nothing to validate", target_ref)
        cycle.prune_backups(root)
        return

    try:
        verb = _gate(root)
    except BaseException:
        footprint.restore()
        printing.warning(
            "The upgrade stopped during its gate; the previous pin, files and "
            "locks are restored{}. The environment may be ahead of the restored "
            "lock: run task setup to bring it back.",
            _residual(root),
        )
        raise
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
