"""The scaffold steps `kiln new` and `kiln generate package` run.

Runs once, before the first `apply`: `uv init`, then a reconcile of the
`pyproject.toml` sections the checks verify.
"""

from __future__ import annotations

import dataclasses
import re
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils

from rn_forge.kiln.config import (
    KilnConfig,
    api_package,
    member_module,
    members,
    package_module,
)
from rn_forge.kiln.modules.core import gitignore
from rn_forge.kiln.modules.python.config import (
    MODULE_PATTERN,
    InternalPackagesPart,
    LibSettings,
    PackagesPart,
)
from rn_forge.kiln.modules.python.pyproject import (
    join_internal,
    join_workspace,
    reconcile_pyproject,
    reconcile_pyprojects,
    tidy,
)
from rn_forge.kiln.modules.python.uv_init import uv_init, write_sample_test

__all__ = [
    "add_internal_package",
    "add_package",
    "declared_modules",
    "package_preflight",
    "reconcile_backend",
    "scaffold_backend",
    "without_members",
]


def scaffold_backend(raw: Path, config: KilnConfig) -> None:
    """Run `uv init` into *raw*: the raw output, before any reconcile.

    For `python-lib` and the web archetypes, also runs `uv init` for each workspace member in
    `config.packages` and wires the workspace table at the root. `uv init`
    itself refuses a directory that already holds a `pyproject.toml`, so *raw*
    must be empty. Writes uv's own ignore body to `raw/.gitignore`, once, from
    `uv_gitignore`, and `SAMPLE_TEST` into each package `uv init` creates.

    Raises:
        AppException: `uv` is not on `PATH`, or exits non-zero.
    """
    manifest = config.manifest
    workspace = manifest.layout == "workspace"
    web = manifest.layout == "web"
    has_members = workspace or web
    if has_members:
        uv_init(raw, name=config.name, bare=True)
        for package in members(config):
            member = raw / package
            member.mkdir(parents=True, exist_ok=True)
            member_name = api_package(config) or Path(package).name
            module = member_module(config, package) if workspace else None
            uv_init(
                member,
                name=member_name,
                bare=False,
                member=True,
                lib=workspace,
                module=module,
            )
            write_sample_test(member, member_name, module)
        DocumentUtils.update(
            raw / "pyproject.toml",
            {
                "tool": {
                    "uv": {
                        "package": False,
                        "workspace": {"members": list(members(config))},
                    }
                }
            },
        )
    else:
        uv_init(raw, name=config.name, bare=False, module=package_module(config))
        write_sample_test(raw, config.name, package_module(config))
    (raw / gitignore.GITIGNORE).write_text(gitignore.uv_gitignore(), encoding="utf-8")


_PACKAGE_NAME = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")


def package_preflight(
    root: Path, config: KilnConfig, name: str, module: str | None = None
) -> None:
    """Refuse every case `generate package` cannot write.

    Raises:
        AppException: The archetype is not `python-lib`, `python-web-api`,
            `python-web-app`, `python-app` or `python-tool`
            (`generate.unsupported-archetype`), *name* is not a kebab-case
            distribution name (`generate.invalid-name`), *module* is not a
            dotted import module (`generate.invalid-module`), or the package
            already exists (`generate.package-exists`).
    """
    if config.manifest.layout not in ("workspace", "web", "single"):
        raise AppException(
            "generate.unsupported-archetype: kiln generate package supports "
            "python-lib, python-app, python-tool, python-web-api and python-web-app, not {}",
            config.archetype,
        )
    if not _PACKAGE_NAME.match(name):
        raise AppException(
            "generate.invalid-name: {!r} is not a kebab-case distribution name", name
        )
    if module is not None and not MODULE_PATTERN.match(module):
        raise AppException(
            "generate.invalid-module: {!r} is not a dotted import module name",
            module,
        )
    relative = f"packages/{name}"
    if relative in members(config) or (root / relative).exists():
        raise AppException("generate.package-exists: {} already exists", relative)


def add_package(
    root: Path,
    config: KilnConfig,
    name: str,
    owner: str,
    repo: str,
    groups: Mapping[str, Sequence[str]],
) -> None:
    """Add the `python-lib` member `packages/<name>` to the repository at *root*.

    Runs `uv init` and the reconcile for the member alone, then lists it in the
    root's workspace members, sources and `workspace` dependency group, and
    writes its `[project.urls]` from *owner* and *repo*.

    Args:
        root: The repository root.
        config: The config, already listing the package.
        name: The package's distribution name.
        owner: The GitHub owner, the config's `repository.owner`.
        repo: The GitHub repository, the config's name.
        groups: The root's dependency groups, by group name.

    Raises:
        AppException: `uv` is not on `PATH`, or exits non-zero.
    """
    relative = f"packages/{name}"
    member = root / relative
    member.mkdir(parents=True, exist_ok=True)
    module = member_module(config, relative)
    uv_init(member, name=name, bare=False, member=True, lib=True, module=module)
    reconcile_pyproject(root, config, Path(relative) / "pyproject.toml", groups)
    join_workspace(root / "pyproject.toml", relative, name)
    remote = f"https://github.com/{owner}/{repo}"
    DocumentUtils.update(
        member / "pyproject.toml",
        {
            "project": {
                "urls": {
                    "Documentation": f"https://{owner}.github.io/{repo}/packages/{name}/latest/",
                    "Source": remote,
                    "Changelog": f"{remote}/blob/main/{relative}/CHANGELOG.md",
                    "Issues": f"{remote}/issues",
                }
            }
        },
    )
    tidy(member / "pyproject.toml")


def reconcile_backend(
    raw: Path,
    workspace: Path,
    config: KilnConfig,
    groups: Mapping[str, Sequence[str]],
) -> None:
    """Copy *raw* into *workspace*, then reconcile its `pyproject.toml` files.

    *raw* is left untouched: the reconcile only ever rewrites the copy.
    *groups* are the root's dependency groups, by group name.
    """
    shutil.copytree(raw, workspace, symlinks=True, dirs_exist_ok=True)
    _reconcile_tree(workspace, config, groups)


def _reconcile_tree(
    root: Path, config: KilnConfig, groups: Mapping[str, Sequence[str]]
) -> None:
    path = root / gitignore.GITIGNORE
    if path.is_file():
        body = path.read_text(encoding="utf-8")
        path.unlink()
        gitignore.append(root, body, "uv")
    reconcile_pyprojects(root, config, groups)


def declared_modules(config: KilnConfig) -> dict[str, str]:
    """A `python-lib`, web or single-package config's `modules` table; empty for any other archetype."""
    settings = _member_settings(config)
    return dict(settings.modules) if settings is not None else {}


def _member_settings(config: KilnConfig) -> PackagesPart | None:
    """The settings whose `packages` `kiln new` adds one by one: a `python-lib`'s, a web app's or a single-package app's."""
    settings = config.settings
    if isinstance(settings, LibSettings):
        return settings
    if config.manifest.layout in ("web", "single") and isinstance(
        settings, InternalPackagesPart
    ):
        return settings
    return None


def without_members(config: KilnConfig) -> KilnConfig:
    """*config* with a `python-lib`'s, web app's or single-package app's `packages` and `modules` emptied."""
    settings = _member_settings(config)
    if settings is None:
        return config
    if not isinstance(settings, LibSettings) and not (
        settings.packages or settings.modules
    ):
        # Nothing to empty: copying would write an explicit `packages = []`.
        return config
    bare = config.document.model_copy(
        update={
            "archetype": settings.model_copy(update={"packages": [], "modules": {}})
        }
    )
    return dataclasses.replace(config, document=bare)


def add_internal_package(
    root: Path,
    config: KilnConfig,
    name: str,
    groups: Mapping[str, Sequence[str]],
) -> None:
    """Add the internal package `packages/<name>` to the web or single-package repository at *root*.

    Runs `uv init` and the reconcile for the package alone, sets its version to
    `0.0.0`, then lists it in the root's workspace members and in the API's
    dependencies and sources. *groups* are the root's dependency groups, by
    group name.
    """
    relative = f"packages/{name}"
    member = root / relative
    member.mkdir(parents=True, exist_ok=True)
    module = member_module(config, relative)
    uv_init(member, name=name, bare=False, member=True, lib=True, module=module)
    write_sample_test(member, name, module)
    reconcile_pyproject(root, config, Path(relative) / "pyproject.toml", groups)
    DocumentUtils.update(member / "pyproject.toml", {"project": {"version": "0.0.0"}})
    join_internal(root, config, relative, name)
