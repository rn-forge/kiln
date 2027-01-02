"""The python module's parts of the [archetype] table."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field, model_validator

from rn_forge.kiln.modules.core.config.schema import ArchetypeSettings

__all__ = [
    "MODULE_PATTERN",
    "ApiPart",
    "AppSettings",
    "InternalPackagesPart",
    "LibSettings",
    "ModulePart",
    "PackagesPart",
    "RawImportsPart",
    "WebApiSettings",
]

_INTERNAL_PACKAGE = re.compile(r"^packages/[a-z][a-z0-9]*(-[a-z0-9]+)*$")

MODULE_PATTERN = re.compile(r"^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)*$")
"""A dotted import module, as `[tool.uv.build-backend] module-name` takes it."""


class RawImportsPart(ArchetypeSettings):
    """The `raw_imports` key of a Python archetype."""

    raw_imports: list[str] = Field(default_factory=list)
    """Repository-relative file globs allowed to import a module that pykit
    replaces, such as one process adapter. `kiln apply` renders each into ruff's
    per-file ignores for TID251. Default: none."""


class PackagesPart(RawImportsPart):
    """A Python archetype's workspace members."""

    packages: list[str] = Field(default_factory=list)
    """Workspace member directories, one per package. `kiln apply` renders each
    member's `pyproject.toml`, tasks and CI entries; adding one needs
    `kiln new` or `init` to create its files first."""
    modules: dict[str, str] = Field(default_factory=dict)
    """The import module of a member whose name differs from its directory,
    keyed by the member's path in `packages`. Changing it rewrites the member's
    build and import-contract settings on `kiln apply`."""

    @model_validator(mode="after")
    def _modules_name_packages(self) -> PackagesPart:
        for package, module in self.modules.items():
            if package not in self.packages:
                raise ValueError(f"modules: {package!r} is not in packages")
            if not MODULE_PATTERN.match(module):
                raise ValueError(
                    f"modules: {module!r} is not a dotted import module name"
                )
        return self


class InternalPackagesPart(PackagesPart):
    """An application archetype's internal workspace packages."""

    @model_validator(mode="after")
    def _entries_are_internal(self) -> InternalPackagesPart:
        for entry in self.packages:
            if not _INTERNAL_PACKAGE.match(entry):
                raise ValueError(f"packages: {entry!r} is not packages/<kebab-name>")
            if entry == getattr(self, "api_dir", None):
                raise ValueError(f"packages: {entry!r} is the API member's api_dir")
        return self


class ModulePart(ArchetypeSettings):
    """The import module of a single-package repository."""

    module: str | None = None
    """The package's dotted import module. Changing it rewrites the build
    backend, import contracts and test and Sonar paths on `kiln apply`. Default:
    the repository name with `-` as `_`."""

    @model_validator(mode="after")
    def _module_is_dotted(self) -> ModulePart:
        if self.module is not None and not MODULE_PATTERN.match(self.module):
            raise ValueError(
                f"module: {self.module!r} is not a dotted import module name"
            )
        return self


class ApiPart(ArchetypeSettings):
    """The API workspace's selectors."""

    backend: Literal["fastapi", "django"] = "fastapi"
    """The backend framework. Changing it re-renders the API member's
    dependencies and starter files on `kiln apply`."""
    api_dir: str = "apps/api"
    """The API member's directory. Changing it moves where `kiln apply` renders
    the member's files; it does not move existing code."""
    api_port: int = Field(default=8000, ge=1, le=65535)
    """The port the API dev server listens on. Changing it rewrites `api:dev`
    and, with a frontend, `web:dev` on `kiln apply`."""


class AppSettings(InternalPackagesPart, ModulePart):
    """The one package of a `python-app` or `python-tool` repository."""


class LibSettings(PackagesPart):
    """A `python-lib` workspace's members and import contracts."""

    import_contracts: Literal["kiln", "own"] = "kiln"
    """Who writes the workspace's `.importlinter`: `kiln` renders it, `own`
    leaves it to the repository. Changing it adds or stops managing the file on
    `kiln apply`."""


class WebApiSettings(ApiPart, InternalPackagesPart):
    """The `python-web-api` archetype's settings: the API, internal packages and raw imports."""
