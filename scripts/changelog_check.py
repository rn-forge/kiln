"""Fail when a golden snapshot changed and the changelog records nothing for it.

Usage: changelog_check.py

Compares the working tree with the base branch: `$GITHUB_BASE_REF`, else `main`.
Exit 0 when nothing is unrecorded, 1 with a finding per snapshot cell, 2 when
there is no base to compare with.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOTS = "tests/fixtures/snapshots"
CHANGELOG = "CHANGELOG.md"
CODE = "changelog.snapshot-unrecorded"
_HEADING = re.compile(r"^## \[([^\]]+)\]")
_UNRELEASED = "Unreleased"


class NoBase(Exception):
    """There is no base commit to compare with."""


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )


def _required(root: Path, *args: str) -> str:
    done = _git(root, *args)
    if done.returncode:
        raise NoBase(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def base_commit(root: Path, branch: str) -> str:
    """The commit to compare with: the merge base of `origin/<branch>` and HEAD.

    A shallow clone has no merge base, so the branch's tip is used. A missing
    `origin/<branch>` is fetched.

    Raises:
        NoBase: The branch cannot be resolved or fetched.
    """
    ref = f"origin/{branch}"
    if _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode:
        shallow = _required(root, "rev-parse", "--is-shallow-repository").strip()
        depth = ["--depth=1"] if shallow == "true" else []
        _required(root, "fetch", "--no-tags", *depth, "origin", branch)
        ref = "FETCH_HEAD"
    merge = _git(root, "merge-base", ref, "HEAD")
    if merge.returncode == 0:
        return merge.stdout.strip()
    return _required(root, "rev-parse", f"{ref}^{{commit}}").strip()


def changed_cells(root: Path, base: str) -> list[str]:
    """The snapshot cells with a file that differs from *base*, or is untracked."""
    listed = _required(
        root, "diff", "--name-only", "--no-renames", "-z", base, "--", SNAPSHOTS
    ) + _required(
        root, "ls-files", "--others", "--exclude-standard", "-z", "--", SNAPSHOTS
    )
    depth = len(SNAPSHOTS.split("/"))
    return sorted({path.split("/")[depth] for path in listed.split("\0") if path})


def _sections(text: str) -> dict[str, set[str]]:
    """The bullet lines under each `## [<name>]` heading."""
    sections: dict[str, set[str]] = {}
    current: set[str] | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            found = _HEADING.match(line)
            current = sections.setdefault(found.group(1), set()) if found else None
        elif current is not None and line.lstrip().startswith("- "):
            current.add(line.strip())
    return sections


def records_a_line(root: Path, base: str) -> bool:
    """Whether the changelog holds a line for the next release that *base* lacks."""
    path = root / CHANGELOG
    head = _sections(path.read_text(encoding="utf-8") if path.is_file() else "")
    shown = _git(root, "show", f"{base}:{CHANGELOG}")
    before = _sections(shown.stdout if shown.returncode == 0 else "")
    added: set[str] = set()
    for name, lines in head.items():
        if name == _UNRELEASED or name not in before:
            added |= lines
    return bool(added - before.get(_UNRELEASED, set()))


def main(root: Path = ROOT) -> int:
    branch = os.environ.get("GITHUB_BASE_REF") or "main"
    try:
        base = base_commit(root, branch)
        cells = changed_cells(root, base)
    except NoBase as error:
        print(f"changelog check: no base to compare with: {error}", file=sys.stderr)
        return 2
    if not cells or records_a_line(root, base):
        return 0
    for cell in cells:
        print(
            f"{CODE}: {cell}: {SNAPSHOTS}/{cell}/ changed since origin/{branch}, "
            f"and {CHANGELOG} has no new line under ## [{_UNRELEASED}]",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    sys.exit(main())
