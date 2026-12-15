"""What `kiln apply` and `kiln upgrade` run after they render."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.docs import generate
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.modules.python.pyproject import drop_root_project

__all__ = ["finalizer"]


def finalizer(root: Path, config: KilnConfig) -> Callable[[], None]:
    """Rewrite the TID251 keys, then regenerate derived docs when MkDocs is on."""
    docs = generate.finalizer(root, config)

    def finalize() -> None:
        drop_root_project(root, config)
        bans.reconcile(root, config)
        if docs is not None:
            docs()

    return finalize
