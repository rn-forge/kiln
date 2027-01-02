"""Upgrade one locked package in `uv.lock` and `pnpm-lock.yaml`.

`uv` and `pnpm` both succeed, and change nothing, when the name is unknown, so
the name is looked up in the lock files first.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from packaging.utils import canonicalize_name

from rn_forge.kiln.devops import failure, proc, uv

Versions = dict[str, list[str]]

# A key of the `packages:` map: two spaces, then `name@version:`, maybe quoted.
_PNPM_KEY = re.compile(r"^  '?([^ '].*?)'?:(?: \{\})?$")


def _pnpm_versions(path: Path) -> Versions:
    """Return the locked versions of each package in `pnpm-lock.yaml`."""
    found: Versions = {}
    in_packages = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith(" "):
            in_packages = line == "packages:"
        elif in_packages and (match := _PNPM_KEY.match(line)):
            name, _, version = match[1].rpartition("@")
            if name and not version.startswith(("file:", "link:")):
                found.setdefault(name, []).append(version)
    return found


def _as_typed(name: str) -> str:
    return name


@dataclass(frozen=True)
class _LockFile:
    name: str
    versions: Callable[[Path], Versions]
    key: Callable[[str], str]
    """The spelling `versions` files a requested name under."""
    command: tuple[str, ...]
    """The command that upgrades one package, without its name."""


_LOCK_FILES = (
    _LockFile(
        "uv.lock",
        uv.locked_versions,
        canonicalize_name,
        ("uv", "lock", "--upgrade-package"),
    ),
    _LockFile(
        "pnpm-lock.yaml",
        _pnpm_versions,
        _as_typed,
        (
            "pnpm",
            "update",
            "--recursive",
            "--no-save",
            "--lockfile-only",
            "--depth",
            "Infinity",
        ),
    ),
)


def _moved(before: Versions, after: Versions, wanted: str) -> list[str]:
    """Return a line for each package whose versions changed, `wanted` first."""
    changed = sorted(
        (n for n in {*before, *after} if before.get(n) != after.get(n)),
        key=lambda n: (n != wanted, n),
    )
    return [
        f"{n} {', '.join(before.get(n, [])) or 'added'}"
        f" → {', '.join(after.get(n, [])) or 'removed'}"
        for n in changed
    ]


def upgrade(root: Path, package: str) -> int:
    """Move `package` to the newest version each lock file allows, then install.

    A lock file is put back as it was when a tool or the install fails, or is
    interrupted.

    Args:
        root: The repository, which holds the lock files.
        package: The one package to move.

    Returns:
        0 when it moved or cannot move, 1 when a command failed, and 2 when no
        lock file holds it.
    """
    files = [f for f in _LOCK_FILES if (root / f.name).is_file()]
    try:
        before = {f: f.versions(root / f.name) for f in files}
    except (OSError, ValueError) as error:
        return failure.fail(f"cannot read a lock file: {error}", 2)
    holding = [f for f in files if f.key(package) in before[f]]
    if not holding:
        return failure.fail(f"no lock file holds '{package}'", 2)
    kept = {root / f.name: (root / f.name).read_bytes() for f in holding}
    installing = False
    try:
        for lock in holding:
            proc.run([*lock.command, package], cwd=root, check=True)
        after = {f: f.versions(root / f.name) for f in holding}
        moved = False
        for lock in holding:
            lines = _moved(before[lock], after[lock], lock.key(package))
            if lines:
                print(lock.name, *lines, sep="\n")
                moved = True
        if all(
            before[f][f.key(package)] == after[f].get(f.key(package)) for f in holding
        ):
            stays = dict.fromkeys(v for f in holding for v in before[f][f.key(package)])
            print(
                f"{holding[0].key(package)} stays at {', '.join(stays)}: your"
                " requirements, or those of the packages that use it, allow no"
                " newer one"
            )
        if moved:
            installing = True
            # So that the child's output does not overtake ours.
            sys.stdout.flush()
            # The `uvx` running this command holds the uv cache; a prune would
            # wait on it for ever.
            proc.run(
                ["task", "sync"],
                cwd=root,
                env={**os.environ, "KILN_SKIP_PRUNE": "1"},
                check=True,
            )
    except BaseException as error:
        for path, content in kept.items():
            path.write_bytes(content)
        if not isinstance(error, (OSError, ValueError, subprocess.CalledProcessError)):
            raise
        hint = "; run `task sync` to bring the environment back" if installing else ""
        return failure.fail(f"{error}; the lock files are as they were{hint}")
    return 0
