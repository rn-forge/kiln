"""The commands kiln tells you to run."""

from __future__ import annotations

import shlex

__all__ = ["force_command"]


def force_command(*paths: str) -> str:
    """The `task kiln:apply` command that approves each of *paths*.

    It names each path once, in the order given, quoted for a shell. It works
    without a terminal.
    """
    flags = " ".join(f"--force {shlex.quote(path)}" for path in dict.fromkeys(paths))
    return f"task kiln:apply -- {flags}"
