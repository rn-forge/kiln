"""What `kiln apply` and `kiln upgrade` run after they render."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from rn_forge.kiln.composition import cycle
from rn_forge.kiln.config import KilnConfig, docs_members
from rn_forge.kiln.modules.core import python_version, versions
from rn_forge.kiln.modules.docs import generate
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.modules.python.pyproject import drop_root_project, pin_ruff_target
from rn_forge.kiln.utils import printing

__all__ = ["finalizer"]


def finalizer(
    root: Path, config: KilnConfig, footprint: cycle.Footprint | None = None
) -> Callable[[], None]:
    """Drop a virtual root's [project], pin its ruff target, rewrite the TID251 keys, raise a `.python-version` that is too old, then regenerate derived docs.

    Every file it is about to write is added to *footprint* first.
    """
    docs = generate.finalizer(root, config)

    def finalize() -> None:
        if footprint is not None:
            paths = set(bans.reconcile(root, config, write=False))
            dropped = drop_root_project(root, config, write=False)
            pinned = pin_ruff_target(root, config, write=False)
            if dropped or pinned:
                paths.add(Path("pyproject.toml"))
            footprint.add(paths)
        drop_root_project(root, config)
        pin_ruff_target(root, config)
        bans.reconcile(root, config)
        _raise_python_version(root, footprint)
        if footprint is not None:
            footprint.add(
                generate.pending(
                    root,
                    docs_members(config),
                    ci_matrix=config.ci_matrix(every_archetype=True),
                    work=config.docs.work,
                )
            )
        docs()

    return finalize


def _raise_python_version(root: Path, footprint: cycle.Footprint | None) -> None:
    """Write kiln's minimum into a `.python-version` that is older or missing."""
    found = python_version.read(root)
    if not found.readable:
        printing.warning(
            ".python-version names no version kiln can read, so it is left as it "
            "is; kiln needs {} or newer",
            versions.PYTHON_VERSION,
        )
        return
    if not found.raised:
        return
    if footprint is not None:
        footprint.add({python_version.PATH})
    (root / python_version.PATH).write_text(found.after, encoding="utf-8", newline="")
    if found.current is None:
        printing.info(
            "Python version {} written to .python-version", versions.PYTHON_VERSION
        )
    else:
        printing.info(
            "Python version {} \u2192 {} in .python-version",
            found.current,
            versions.PYTHON_VERSION,
        )
