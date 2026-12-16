"""Add a package to a `python-lib` repository; `kiln new` and `kiln generate` share it."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.generation import ApplyResult

from rn_forge.kiln.config import members
from rn_forge.kiln.constants import CONFIG_PATH
from rn_forge.kiln.modules.core import cycle
from rn_forge.kiln.modules.core.config import catalog
from rn_forge.kiln.modules.core.config.manager import ConfigManager
from rn_forge.kiln.modules.core.names import module_name
from rn_forge.kiln.modules.docs import generate as docs_generator
from rn_forge.kiln.modules.docs import scaffold as docs_scaffold
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.modules.python import scaffold as python_scaffold

__all__ = ["add_package"]


def add_package(root: Path, name: str, module: str | None) -> ApplyResult:
    """Add the package NAME to the `python-lib` repository at *root*; see `generate_package`."""
    config = ConfigManager().load(root)
    python_scaffold.package_preflight(root, config, name, module)
    # A dry run still refuses on drift, so nothing is written for a repository
    # the closing apply would refuse.
    cycle.apply(root, dry_run=True)
    relative = f"packages/{name}"

    section: dict[str, object] = {"packages": [*members(config), relative]}
    if module is not None and module != module_name(name):
        section["modules"] = {relative: module}
    DocumentUtils.update(root / CONFIG_PATH, {"archetype": section})
    config = ConfigManager().load(root)
    catalog.write(root, config)
    python_scaffold.add_package(root, config, name, config.owner, config.name)
    docs_scaffold.add_package(root, config, name)
    result = cycle.apply(root)
    bans.reconcile(root, config)
    docs_generator.generate(
        root, members(config), ci_matrix=config.ci_matrix(every_archetype=True)
    )
    return result
