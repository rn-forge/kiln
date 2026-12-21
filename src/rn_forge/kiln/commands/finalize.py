"""What `kiln apply` and `kiln upgrade` run after they render."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.docs import generate
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.modules.python.pyproject import drop_root_project, pin_ruff_target

__all__ = ["finalizer"]


def finalizer(root: Path, config: KilnConfig) -> Callable[[], None]:
    """Drop a virtual root's [project], pin its ruff target, rewrite the TID251 keys, then regenerate derived docs."""
    docs = generate.finalizer(root, config)

    def finalize() -> None:
        drop_root_project(root, config)
        pin_ruff_target(root, config)
        bans.reconcile(root, config)
        docs()

    return finalize
