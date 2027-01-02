"""`kiln diff`: unified diff of on-disk content against a fresh render."""

from __future__ import annotations

import dataclasses
import difflib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Annotated

from rn_forge.cli import Argument, CliOptions
from rn_forge.commons import generation
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import console

from rn_forge.kiln.commands import output
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.inventory import KINDS, inventory
from rn_forge.kiln.modules.core import python_version, umbrella
from rn_forge.kiln.modules.core.checks.generated import block_body

__all__ = ["diff"]


def diff(
    paths: Annotated[
        list[Path] | None,
        Argument(help="Generated files to show; none shows every one."),
    ] = None,
    old: str | None = None,
    json: bool = False,
) -> None:
    """Unified diff of on-disk content against a fresh render, writing nothing.

    With no PATHS, every managed and block artifact whose disk content differs
    from its fresh render is diffed, and so is every file and block an apply
    would remove because kiln no longer renders it; PATHS (generated files,
    relative to the current directory) limit it to those files. A
    `.python-version` that an apply would raise or write is shown too, and
    PATHS may name it.

    `--old` is another repository's checkout: instead of diffing the artifacts,
    list every file of this (reference) repository and of that one with its
    class and whether the bytes match; exits 0. It excludes PATHS.

    Raises:
        AppException: A path is not a generated file, a difference was found —
            `diff(1)`'s own exit-1 convention — or `--old` is not a git
            repository or is given with PATHS.
    """
    CliOptions.current(json_output=json).apply()
    if old is not None:
        if paths:
            raise AppException("inventory.paths-with-old: --old takes no paths")
        _diff_inventory(old)
        return
    _diff_artifacts(paths or [])


def _diff_inventory(old: str) -> None:
    rows = inventory(umbrella.find_root(Path.cwd()), Path(old))

    def inventory_text() -> None:
        for row in rows:
            console.print(f"{row.kind:<11} {row.status:<15} {row.path}", markup=False)
        console.print(
            ", ".join(f"{sum(r.kind == kind for r in rows)} {kind}" for kind in KINDS),
            markup=False,
        )

    output.emit(
        {"inventory": [dataclasses.asdict(row) for row in rows]}, inventory_text
    )


def _diff_artifacts(paths: list[Path]) -> None:
    root = umbrella.find_root(Path.cwd())
    prepared = cycle.prepare(root)
    changes = prepared.plan.changes

    version_path = python_version.PATH.as_posix()
    show_version = True
    if paths:
        wanted = {_relative(root, path): path for path in paths}
        for relative, given in wanted.items():
            if relative != version_path and not any(
                c.path == relative for c in changes
            ):
                raise AppException(
                    "diff.unknown-path: {} is not a generated file", given
                )
        changes = [c for c in changes if c.path in wanted]
        show_version = version_path in wanted

    diffs = _diffs(root, changes, prepared.store.load())
    if show_version and (text := _python_version_diff(root)):
        diffs.append((version_path, text))

    def diff_text() -> None:
        for _, text in diffs:
            console.print(text, markup=False)

    output.emit(
        {"diffs": [{"path": path, "diff": text} for path, text in diffs]}, diff_text
    )

    if diffs:
        raise AppException("{} artifact(s) differ from disk", len(diffs))


def _relative(root: Path, path: Path) -> str:
    resolved = (Path.cwd() / path).resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _diffs(
    root: Path,
    changes: Sequence[generation.Change],
    entries: Mapping[str, generation.StateEntry],
) -> list[tuple[str, str]]:
    """`(path, unified diff)` for every change an apply would make to a managed file or block."""
    results: list[tuple[str, str]] = []
    for change in changes:
        artifact = change.artifact
        if artifact is None:
            text = _removal(root, change, entries)
        elif artifact.kind is generation.ArtifactKind.SEEDED:
            continue
        else:
            text = generation.diff(root, change)
        if text:
            results.append((change.path, text))
    return results


def _removal(
    root: Path,
    change: generation.Change,
    entries: Mapping[str, generation.StateEntry],
) -> str:
    """The diff of a file or block kiln no longer renders; `""` if an apply only forgets it."""
    if change.intent not in (generation.Action.DELETE, generation.Action.REMOVE):
        return ""
    # newline="" keeps CRLF, as the library reads it.
    with (root / change.path).open(encoding="utf-8", newline="") as handle:
        disk = handle.read()
    after = "/dev/null"
    if change.intent is generation.Action.REMOVE:
        begin = entries[change.key].begin_marker or ""
        disk = block_body(disk, begin) or ""
        after = change.path
    return "".join(
        difflib.unified_diff(
            disk.splitlines(keepends=True),
            [],
            fromfile=change.path,
            tofile=after,
        )
    )


def _python_version_diff(root: Path) -> str:
    """The diff an apply would make to `.python-version`; `""` if it writes nothing."""
    found = python_version.read(root)
    if not found.raised:
        return ""
    name = python_version.PATH.as_posix()
    lines = difflib.unified_diff(
        found.before.splitlines(keepends=True),
        found.after.splitlines(keepends=True),
        fromfile="/dev/null" if found.current is None else name,
        tofile=name,
    )
    # A file may end without a newline, which would run two lines together.
    return "".join(line if line.endswith("\n") else f"{line}\n" for line in lines)
