"""The git adapter: the revisions, changes and tags the planner reads."""

from __future__ import annotations

import re
from pathlib import Path

from rn_forge.kiln.devops import proc

# A revision name never starts with `-`, so it cannot be read as a git option.
REVISION = r"[A-Za-z0-9_][A-Za-z0-9_./@-]*"


def usable_base(root: Path, base: str) -> bool:
    """Return whether `base` is a plain revision name for a commit that is an ancestor of `HEAD`."""
    if re.fullmatch(REVISION, base) is None:
        return False
    exists = ["git", "cat-file", "-e", "--end-of-options", f"{base}^{{commit}}"]
    ancestor = ["git", "merge-base", "--is-ancestor", "--end-of-options", base, "HEAD"]
    return (
        proc.run(exists, cwd=root, capture=True).returncode == 0
        and proc.run(ancestor, cwd=root, capture=True).returncode == 0
    )


def changed_files(root: Path, base: str) -> list[str]:
    """Return the paths changed between `base` and `HEAD`.

    Raises:
        ValueError: When `base` is not a plain revision name.
    """
    if not re.fullmatch(REVISION, base):
        raise ValueError(f"invalid base {base!r}")
    out = proc.run(
        ["git", "diff", "--name-only", "--end-of-options", f"{base}...HEAD"],
        cwd=root,
        capture=True,
        check=True,
    ).stdout
    return out.splitlines()


def tags_at_head(root: Path) -> list[str]:
    """Return the tags that point at `HEAD`."""
    return proc.run(
        ["git", "tag", "--points-at", "HEAD"], cwd=root, capture=True, check=True
    ).stdout.split()
