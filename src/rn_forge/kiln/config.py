"""The committed `.rn-forge/kiln/config.toml`, validated.

`KilnConfig` is what every module's artifacts and checks read.
`rn_forge.kiln.composition.manager.load` reads one, validating the file
against this kiln's schema every time.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import (
    Field,
    SerializeAsAny,
    ValidationInfo,
    field_validator,
    model_validator,
)

from rn_forge.kiln import archetypes
from rn_forge.kiln.archetypes import RN_FORGE_PREFIX, Archetype, Dependencies
from rn_forge.kiln.constants import DOCS_SITE_VERBS, ROOT_VERBS, WEB_APP_VERBS
from rn_forge.kiln.modules.cicd import controls, registry
from rn_forge.kiln.modules.cicd.config import CiConfig, resolve_release
from rn_forge.kiln.modules.core.config.schema import (
    ArchetypeSettings,
    KilnPin,
    RepositoryConfig,
    RootConfig,
)
from rn_forge.kiln.modules.core.names import module_name
from rn_forge.kiln.modules.docs.config import DocsConfig
from rn_forge.kiln.modules.node.angular import WEB_PROJECT
from rn_forge.kiln.modules.node.config import NodeLibSettings, NodeReleasePart, WebPart
from rn_forge.kiln.modules.node.frontends import FRONTENDS, Frontend
from rn_forge.kiln.modules.python.backends import BACKENDS, Backend
from rn_forge.kiln.modules.python.config import (
    ApiPart,
    AppSettings,
    InternalPackagesPart,
    LibSettings,
    ModulePart,
    PackagesPart,
    RawImportsPart,
    WebApiSettings,
)
from rn_forge.kiln.modules.tasks.config import TasksConfig

__all__ = [
    "SECTION_OWNERS",
    "SETTINGS_MODELS",
    "ConfigDocument",
    "KilnConfig",
    "WebAppSettings",
    "api_module",
    "api_package",
    "api_settings",
    "backend_row",
    "docs_members",
    "for_config",
    "frontend_row",
    "import_contracts",
    "internal_packages",
    "is_virtual_root",
    "member_module",
    "members",
    "package_module",
    "part",
    "program_name",
    "pyproject_paths",
    "raw_imports",
    "release_group",
    "repository_description",
    "root_verbs",
    "settings_model",
    "web_project",
    "web_settings",
]


_TOOLING = "rn-forge-tooling"

_MKDOCS_VALIDATE = ("docs:build",)


class WebAppSettings(ApiPart, WebPart, InternalPackagesPart):
    """The `python-web-app` archetype's settings: the API, the frontend, internal packages and raw imports."""

    @model_validator(mode="after")
    def _ports_differ(self) -> WebAppSettings:
        if self.api_port == self.web_port:
            raise ValueError(f"api_port and web_port are both {self.api_port}")
        return self


SETTINGS_MODELS: dict[str, type[ArchetypeSettings]] = {
    model.__name__: model
    for model in (
        ArchetypeSettings,
        AppSettings,
        LibSettings,
        WebApiSettings,
        WebAppSettings,
        NodeLibSettings,
    )
}
"""Every archetype settings model, by the name an `archetype.toml` gives it."""


def settings_model(archetype: str) -> type[ArchetypeSettings]:
    """The model *archetype*'s manifest names for its `[archetype]` table."""
    return SETTINGS_MODELS[archetypes.load(archetype).settings]


class ConfigDocument(RootConfig):
    """A whole `config.toml`: the root sections and every module's section."""

    archetype: SerializeAsAny[ArchetypeSettings] = Field(
        default_factory=ArchetypeSettings, validate_default=True
    )
    docs: DocsConfig = Field(default_factory=DocsConfig)
    tasks: TasksConfig = Field(default_factory=TasksConfig)
    ci: CiConfig = Field(default_factory=CiConfig)

    @field_validator("archetype", mode="before")
    @classmethod
    def _archetype_settings(
        cls, value: object, info: ValidationInfo
    ) -> ArchetypeSettings:
        repository = info.data.get("repository")
        name = (
            repository.archetype if isinstance(repository, RepositoryConfig) else None
        )
        model = (
            settings_model(name) if name in archetypes.shipped() else ArchetypeSettings
        )
        if isinstance(value, ArchetypeSettings):
            value = value.model_dump(exclude_unset=True)
        return model.model_validate(value or {})


SECTION_OWNERS: dict[str, str] = {
    "archetype": "python",
    "docs": "docs",
    "tasks": "tasks",
    "ci": "cicd",
}
"""Each module section's table, and the module whose rules it configures."""


@dataclass(frozen=True, slots=True)
class KilnConfig:
    """A validated config: the composed document, and typed reads of it."""

    document: ConfigDocument

    @property
    def archetype(self) -> str:
        """The repo's shape and dependency set."""
        return self.document.repository.archetype

    @property
    def lifecycle(self) -> bool:
        """Whether the repo installs itself; only the python-tool archetype does."""
        return self.manifest.lifecycle

    @property
    def manifest(self) -> Archetype:
        """The archetype's manifest: what it is and what it can do."""
        return archetypes.load(self.archetype)

    @property
    def name(self) -> str:
        """The repository name."""
        return self.document.repository.name

    @property
    def owner(self) -> str:
        """The GitHub owner that holds the repository."""
        return self.document.repository.owner

    @property
    def ci(self) -> CiConfig:
        """The `[ci]` section."""
        return self.document.ci

    @property
    def docs(self) -> DocsConfig:
        """The `[docs]` section."""
        return self.document.docs

    @property
    def tasks(self) -> TasksConfig:
        """The `[tasks]` section."""
        return self.document.tasks

    @property
    def kiln_pin(self) -> KilnPin | None:
        """The `[kiln]` pin, or `None` when the repository declares none."""
        return self.document.kiln

    @property
    def settings(self) -> ArchetypeSettings:
        """The `[archetype]` table, as the archetype's own model."""
        return self.document.archetype

    @property
    def docs_site_dir(self) -> str:
        """Where `mkdocs` builds the site: `[docs] site_dir`, else mkdocs's own `site`."""
        return self.docs.site_dir or "site"

    @property
    def release(self) -> str:
        """The release mode: `[ci] release`, or the archetype's default.

        Raises:
            ValueError: the mode does not fit the archetype.
        """
        return resolve_release(self.ci, self.archetype)

    @property
    def licenses_enabled(self) -> bool:
        """Whether the registry's licences check runs for this repository."""
        return "licenses" in self.ci_checks

    @property
    def ci_checks(self) -> frozenset[str]:
        """The names of the registry's CI checks that run for this repository."""
        return registry.enabled_names(self.ci, self.archetype, len(members(self)))

    def ci_matrix(self, *, every_archetype: bool = False) -> str:
        """The CI checks matrix: this archetype's column, or every archetype's."""
        return registry.render_matrix(None if every_archetype else self.archetype)

    def security_controls(self) -> str:
        """The security control catalog for this archetype."""
        return controls.render_catalog(self.archetype)

    def to_document(self) -> dict[str, Any]:
        """The config as a TOML-ready mapping, defaults included."""
        return self.document.model_dump(by_alias=True, exclude_none=True, mode="json")


def part[P: ArchetypeSettings](config: KilnConfig, kind: type[P]) -> P | None:
    """*config*'s settings when they carry *kind*'s fields, else None."""
    settings = config.settings
    return settings if isinstance(settings, kind) else None


def internal_packages(config: KilnConfig) -> list[dict[str, str]]:
    """Each internal package of *config* as its directory, distribution name and import module."""
    settings = part(config, InternalPackagesPart)
    entries = settings.packages if settings else []
    return [
        {"dir": entry, "name": Path(entry).name, "module": member_module(config, entry)}
        for entry in entries
    ]


def members(config: KilnConfig) -> tuple[str, ...]:
    """Workspace member directories: `(api_dir, *packages)` for a web archetype, `packages` where the settings have them, else empty."""
    api = api_settings(config)
    if api is not None:
        packages = part(config, PackagesPart)
        return (api.api_dir, *(packages.packages if packages else ()))
    packages = part(config, PackagesPart)
    if packages is not None:
        return tuple(packages.packages)
    return ()


def member_module(config: KilnConfig, package: str) -> str:
    """The import module of member *package*: its `modules` entry, else the name derived from its directory."""
    packages = part(config, PackagesPart)
    if packages is not None and package in packages.modules:
        return packages.modules[package]
    return module_name(Path(package).name)


def package_module(config: KilnConfig) -> str:
    """A single-package repository's import module: the declared `module`, else the repository name with `-` as `_`."""
    single = part(config, ModulePart)
    declared = single.module if single is not None else None
    return declared or module_name(config.name)


def program_name(config: KilnConfig) -> str:
    """The name the repository's program runs under: `[cli] name`, else the repository name."""
    return (config.document.cli or {}).get("name") or config.name


def repository_description(config: KilnConfig) -> str:
    """What the repository is: `[repository] description`, else a text naming it."""
    return (
        config.document.repository.description
        or f"{config.name} — architecture, guides, and API reference."
    )


def docs_members(config: KilnConfig) -> tuple[str, ...]:
    """The members a docs site covers: `packages` for a `LibSettings` archetype, else empty."""
    return members(config) if part(config, LibSettings) is not None else ()


def api_package(config: KilnConfig) -> str | None:
    """The API member's distribution name, `<name>-api`, when the settings carry an API."""
    return f"{config.name}-api" if api_settings(config) is not None else None


def api_module(config: KilnConfig) -> str | None:
    """The API member's import module, when the settings carry an API."""
    package = api_package(config)
    return module_name(package) if package is not None else None


def web_project(config: KilnConfig) -> str | None:
    """The frontend's Nx project name, when the settings carry a frontend."""
    web = web_settings(config)
    return WEB_PROJECT if web is not None and web.web_dir else None


def api_settings(config: KilnConfig) -> ApiPart | None:
    """The settings as the API part, when they carry one."""
    return part(config, ApiPart)


def web_settings(config: KilnConfig) -> WebPart | None:
    """The settings as the frontend part, when they carry one."""
    return part(config, WebPart)


def backend_row(config: KilnConfig) -> Backend | None:
    """The row of the repository's API backend, when the settings carry one."""
    api = api_settings(config)
    return BACKENDS.get(api.backend) if api is not None else None


def frontend_row(config: KilnConfig) -> Frontend | None:
    """The row of the repository's frontend, when the settings carry one."""
    web = web_settings(config)
    return FRONTENDS.get(web.frontend) if web is not None else None


def raw_imports(config: KilnConfig) -> tuple[str, ...]:
    """File globs the archetype's table lets import a replaced module; empty when it has none."""
    raw = part(config, RawImportsPart)
    return tuple(raw.raw_imports) if raw is not None else ()


def import_contracts(config: KilnConfig) -> str:
    """`own` when a `python-lib` repo writes its own import contracts, else `kiln`."""
    lib = part(config, LibSettings)
    return lib.import_contracts if lib is not None else "kiln"


def release_group(config: KilnConfig) -> str:
    """`independent` when a `node-lib` releases each project on its own, else `fixed`."""
    release = part(config, NodeReleasePart)
    return release.release_group if release is not None else "fixed"


def root_verbs(config: KilnConfig) -> tuple[str, ...]:
    """The root verbs *config*'s archetype renders and requires."""
    if config.manifest.layout == "docs":
        return DOCS_SITE_VERBS
    return ROOT_VERBS + (WEB_APP_VERBS if config.manifest.frontend else ())


def for_config(config: KilnConfig) -> Archetype:
    """The archetype *config* names, adjusted by its settings.

    A `python-tool` adds `rn-forge-tooling` to the dependency set,
    the API's `backend` (a web archetype only) adds `rn-forge-<backend>`, and
    the docs gate and an enabled licences check add their tasks to
    `required_validate`.

    Raises:
        AppException: The config names an archetype this kiln does not ship.
    """
    archetype = archetypes.load(config.archetype)
    required = list(archetype.dependencies.required)
    allowed = list(archetype.dependencies.allowed)
    api = api_settings(config)
    if api is not None and api.backend:
        framework = f"{RN_FORGE_PREFIX}{api.backend}"
        required += [framework] if framework not in required else []
        allowed += [framework] if framework not in allowed else []
    if config.lifecycle:
        required += [_TOOLING] if _TOOLING not in required else []
        allowed += [_TOOLING] if _TOOLING not in allowed else []

    required_validate = list(archetype.required_validate)
    required_validate += _MKDOCS_VALIDATE
    if config.licenses_enabled:
        stack = "node" if archetype.layout == "node" else "python"
        required_validate.append(f"{stack}:lint:licenses")

    return archetype.model_copy(
        update={
            "dependencies": Dependencies(required=required, allowed=allowed),
            "required_validate": required_validate,
        }
    )


def pyproject_paths(config: KilnConfig) -> tuple[Path, ...]:
    """Every `pyproject.toml` in the repo: the root, plus each workspace member."""
    return (
        Path("pyproject.toml"),
        *(Path(p) / "pyproject.toml" for p in members(config)),
    )


def is_virtual_root(config: KilnConfig) -> bool:
    """Whether the root `pyproject.toml` is a virtual workspace root with no `[project]`."""
    return config.manifest.layout != "single"
