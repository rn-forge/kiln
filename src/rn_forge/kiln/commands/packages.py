"""Add a package to a `python-lib`, web or single-package repository; `kiln new` and `kiln generate` share it."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.generation import ApplyResult

from rn_forge.kiln.composition import catalog, cycle, tooling
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.config import docs_members, internal_packages, members
from rn_forge.kiln.constants import CONFIG_PATH
from rn_forge.kiln.modules.core.names import module_name
from rn_forge.kiln.modules.docs import generate as docs_generator
from rn_forge.kiln.modules.docs import scaffold as docs_scaffold
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.modules.python import scaffold as python_scaffold

__all__ = ["add_package"]


def add_package(root: Path, name: str, module: str | None) -> ApplyResult:
    """Add the package NAME to the `python-lib`, web or single-package repository at *root*; see `generate_package`."""
    config = ConfigManager().load(root)
    internal = config.manifest.layout in ("web", "single")
    python_scaffold.package_preflight(root, config, name, module)
    # A dry run still refuses on drift, so nothing is written for a repository
    # the closing apply would refuse.
    cycle.apply(root, dry_run=True)
    relative = f"packages/{name}"

    listed = (
        [*(p["dir"] for p in internal_packages(config)), relative]
        if internal
        else [*members(config), relative]
    )
    section: dict[str, object] = {"packages": listed}
    if module is not None and module != module_name(name):
        section["modules"] = {relative: module}
    DocumentUtils.update(root / CONFIG_PATH, {"archetype": section})
    config = ConfigManager().load(root)
    catalog.write(root, config)
    if internal:
        python_scaffold.add_internal_package(
            root, config, name, tooling.root_groups(config)
        )
    else:
        python_scaffold.add_package(
            root,
            config,
            name,
            config.owner,
            config.name,
            tooling.root_groups(config),
        )
        docs_scaffold.add_package(root, config, name)
    result = cycle.apply(root)
    bans.reconcile(root, config)
    docs_generator.generate(
        root,
        docs_members(config),
        ci_matrix=config.ci_matrix(every_archetype=True),
        work=config.docs.work,
    )
    return result
