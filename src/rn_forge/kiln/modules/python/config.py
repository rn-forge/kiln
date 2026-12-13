"""The `[archetype.<name>]` config section."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.core.config.schema import ConfigModel
from rn_forge.kiln.modules.core.names import module_name

__all__ = [
    "MODULE_PATTERN",
    "AppConfig",
    "ArchetypeConfig",
    "LibConfig",
    "NodeLibConfig",
    "PackagesConfig",
    "WebApiConfig",
    "WebAppConfig",
]

MODULE_PATTERN = re.compile(r"^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)*$")
"""A dotted import module, as `[tool.uv.build-backend] module-name` takes it."""


class PackagesConfig(ConfigModel):
    """A Python archetype's workspace members."""

    packages: list[str] = Field(default_factory=list)
    """Workspace member directories, one per package. `kiln apply` renders each
    member's `pyproject.toml`, tasks and CI entries; adding one needs
    `kiln new` or `init` to create its files first."""
    modules: dict[str, str] = Field(default_factory=dict)
    """The import module of a member whose name differs from its directory,
    keyed by the member's path in `packages`. Changing it rewrites the member's
    build and import-contract settings on `kiln apply`."""
    raw_imports: list[str] = Field(default_factory=list)
    """Repository-relative file globs allowed to import a module that pykit
    replaces, such as one process adapter. `kiln apply` renders each into ruff's
    per-file ignores for TID251. Default: none."""

    @model_validator(mode="after")
    def _modules_name_packages(self) -> PackagesConfig:
        for package, module in self.modules.items():
            if package not in self.packages:
                raise ValueError(f"modules: {package!r} is not in packages")
            if not MODULE_PATTERN.match(module):
                raise ValueError(
                    f"modules: {module!r} is not a dotted import module name"
                )
        return self


class AppConfig(PackagesConfig):
    """The one package of a `python-app` or `python-tool` repository."""

    module: str | None = None
    """The package's dotted import module. Changing it rewrites the build
    backend, import contracts and test and Sonar paths on `kiln apply`. Default:
    the repository name with `-` as `_`."""

    @model_validator(mode="after")
    def _module_is_dotted(self) -> AppConfig:
        if self.module is not None and not MODULE_PATTERN.match(self.module):
            raise ValueError(
                f"module: {self.module!r} is not a dotted import module name"
            )
        return self


class LibConfig(PackagesConfig):
    """A `python-lib` workspace's members and import contracts."""

    import_contracts: Literal["kiln", "own"] = "kiln"
    """Who writes the workspace's `.importlinter`: `kiln` renders it, `own`
    leaves it to the repository. Changing it adds or stops managing the file on
    `kiln apply`."""


class WebApiConfig(ConfigModel):
    """The API workspace's selectors."""

    backend: Literal["fastapi", "django"] = "fastapi"
    """The backend framework. Changing it re-renders the API member's
    dependencies and starter files on `kiln apply`."""
    api_dir: str = "apps/api"
    """The API member's directory. Changing it moves where `kiln apply` renders
    the member's files; it does not move existing code."""
    admin_ui: bool = False
    """Whether the API serves an admin UI. Reserved: `kiln apply` renders
    nothing from it yet."""
    raw_imports: list[str] = Field(default_factory=list)
    """Repository-relative file globs allowed to import a module that pykit
    replaces, such as one process adapter. `kiln apply` renders each into ruff's
    per-file ignores for TID251. Default: none."""


class WebAppConfig(ConfigModel):
    """The API and frontend workspace's selectors."""

    backend: Literal["fastapi", "django"] = "fastapi"
    """The backend framework. Changing it re-renders the API member's
    dependencies and starter files on `kiln apply`."""
    frontend: Literal["angular", "react", "svelte"] = "angular"
    """The frontend framework. Changing it re-renders the frontend member's
    files and tasks on `kiln apply`."""
    api_dir: str = "apps/api"
    """The API member's directory. Changing it moves where `kiln apply` renders
    the member's files; it does not move existing code."""
    web_dir: str = "apps/web"
    """The frontend member's directory. Changing it moves where `kiln apply`
    renders the member's files; it does not move existing code."""
    raw_imports: list[str] = Field(default_factory=list)
    """Repository-relative file globs allowed to import a module that pykit
    replaces, such as one process adapter. `kiln apply` renders each into ruff's
    per-file ignores for TID251. Default: none."""


class NodeLibConfig(ConfigModel):
    """The `node-lib` archetype's settings."""

    release_group: Literal["fixed", "independent"] = "fixed"
    """How the publishable projects release. `fixed` releases them together
    under one `v<version>` tag; `independent` versions, tags and releases each
    project on its own, as `<project>-v<version>`. `kiln new` seeds `nx.json`
    for it; changing it later re-renders the tasks, CI and standard on
    `kiln apply`, and `nx.json`, which the repository owns, is edited by
    hand."""


class ArchetypeConfig(ConfigModel):
    """Settings of the repository's archetype, in one table named for it."""

    python_app: AppConfig | None = Field(
        default=None, alias=ArchetypeName.PYTHON_APP.value
    )
    """The `python-app` archetype's settings."""
    python_tool: AppConfig | None = Field(
        default=None, alias=ArchetypeName.PYTHON_TOOL.value
    )
    """The `python-tool` archetype's settings."""
    python_lib: LibConfig | None = Field(
        default=None, alias=ArchetypeName.PYTHON_LIB.value
    )
    """The `python-lib` archetype's settings."""
    python_web_api: WebApiConfig | None = Field(
        default=None, alias=ArchetypeName.PYTHON_WEB_API.value
    )
    """The `python-web-api` archetype's settings."""
    python_web_app: WebAppConfig | None = Field(
        default=None, alias=ArchetypeName.PYTHON_WEB_APP.value
    )
    """The `python-web-app` archetype's settings."""
    node_lib: NodeLibConfig | None = Field(
        default=None, alias=ArchetypeName.NODE_LIB.value
    )
    """The `node-lib` archetype's settings."""

    def _section(self, archetype: str) -> ConfigModel | None:
        for field_name, field in type(self).model_fields.items():
            if field.alias == archetype:
                return getattr(self, field_name)
        return None

    def packages_for(self, archetype: str) -> list[str]:
        """The `packages` list of *archetype*'s table, or empty without one."""
        section = self._section(archetype)
        return list(section.packages) if isinstance(section, PackagesConfig) else []

    def module_for(self, archetype: str, package: str) -> str:
        """The import module of *package*: its `modules` entry, or the name derived from its path."""
        section = self._section(archetype)
        if isinstance(section, PackagesConfig) and package in section.modules:
            return section.modules[package]
        return module_name(Path(package).name)

    def raw_imports_for(self, archetype: str) -> list[str]:
        """The `raw_imports` of *archetype*'s table, or empty without one."""
        section = self._section(archetype)
        return list(getattr(section, "raw_imports", []))

    def module_of(self, archetype: str) -> str | None:
        """The declared import module of a single-package *archetype*, or None."""
        section = self._section(archetype)
        return section.module if isinstance(section, AppConfig) else None

    def import_contracts_for(self, archetype: str) -> str:
        """Who writes *archetype*'s import contracts: `kiln`, or `own` for a library."""
        section = self._section(archetype)
        return section.import_contracts if isinstance(section, LibConfig) else "kiln"

    def web_for(self, archetype: str) -> WebApiConfig | WebAppConfig | None:
        """*archetype*'s web selectors table, or None without one or off one."""
        section = self._section(archetype)
        return section if isinstance(section, WebApiConfig | WebAppConfig) else None
