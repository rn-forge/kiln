"""`kiln diff`: unified diff of on-disk content against a fresh render."""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

from rn_forge.cli import Argument, CliOptions
from rn_forge.commons import generation
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import console

from rn_forge.kiln.commands import output
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.inventory import KINDS, inventory
from rn_forge.kiln.modules.core import umbrella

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
    from its fresh render is diffed; PATHS (generated files, relative to the
    current directory) limit it to those files.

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
    changes = cycle.prepare(root).plan.changes

    if paths:
        wanted = {_relative(root, path): path for path in paths}
        for relative, given in wanted.items():
            if not any(c.path == relative for c in changes):
                raise AppException(
                    "diff.unknown-path: {} is not a generated file", given
                )
        changes = [c for c in changes if c.path in wanted]

    diffs = _diffs(root, changes)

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


def _diffs(root: Path, changes: Sequence[generation.Change]) -> list[tuple[str, str]]:
    """`(path, unified diff)` for every managed/block change that differs from disk."""
    results: list[tuple[str, str]] = []
    for change in changes:
        artifact = change.artifact
        if artifact is None or artifact.kind is generation.ArtifactKind.SEEDED:
            continue
        text = generation.diff(root, change)
        if text:
            results.append((artifact.path, text))
    return results
