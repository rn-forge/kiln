"""The committed `.rn-forge/kiln/config.toml`, validated.

`KilnConfig` is what every module's artifacts and checks read. Loading one goes
through the config manager, so the file is validated against this kiln's
schema every time it is read.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import Field, SerializeAsAny, ValidationInfo, field_validator

from rn_forge.kiln import archetypes
from rn_forge.kiln.constants import ArchetypeName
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
from rn_forge.kiln.modules.python.config import (
    ApiPart,
    AppSettings,
    LibSettings,
    ModulePart,
    PackagesPart,
    RawImportsPart,
    WebApiSettings,
)
from rn_forge.kiln.modules.tasks.config import TasksConfig

if TYPE_CHECKING:
    from rn_forge.kiln.modules.tasks.surface import PublicTask

__all__ = [
    "SECTION_OWNERS",
    "SETTINGS_MODELS",
    "ConfigDocument",
    "KilnConfig",
    "WebAppSettings",
    "settings_model",
]


class WebAppSettings(ApiPart, WebPart, RawImportsPart):
    """The `python-web-app` archetype's settings: the API, the frontend, and raw imports."""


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

    @classmethod
    def load(cls, root: Path) -> KilnConfig:
        """Read and validate *root*'s config.

        Raises:
            AppException: The file is missing, unparseable, from a newer kiln,
                or invalid — naming every failing key by its dotted path.
        """
        # The manager composes module schemas, and modules import this class.
        from rn_forge.kiln.modules.core.config.manager import ConfigManager

        return ConfigManager().load(root)

    @property
    def archetype(self) -> str:
        """The repo's shape and dependency set."""
        return self.document.repository.archetype

    @property
    def lifecycle(self) -> bool:
        """Whether the repo installs itself; the python-tool archetype always does."""
        return (
            self.document.repository.lifecycle
            or self.archetype == ArchetypeName.PYTHON_TOOL
        )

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
    def docs_profile(self) -> str:
        """`mkdocs`, `external` or `none`."""
        return self.docs.profile

    @property
    def docs_site_dir(self) -> str:
        """Where `mkdocs` builds the site: `[docs] site_dir`, else mkdocs's own `site`."""
        return self.docs.site_dir or "site"

    @property
    def ci_provider(self) -> str:
        """`github`; `ado` is reserved."""
        return self.ci.provider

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
        return registry.enabled_names(self.ci, self.archetype, len(self.packages))

    def ci_matrix(self, *, every_archetype: bool = False) -> str:
        """The CI checks matrix: this archetype's column, or every archetype's."""
        return registry.render_matrix(None if every_archetype else self.archetype)

    def security_controls(self) -> str:
        """The security control catalog for this archetype."""
        return controls.render_catalog(self.archetype)

    def public_tasks(self) -> list[PublicTask]:
        """Every task the repository's task files expose."""
        # tasks.surface imports this class, so a module-level import cycles.
        from rn_forge.kiln.modules.tasks.surface import public_tasks

        return public_tasks(self)

    @property
    def is_workspace(self) -> bool:
        """Whether the repository is a `python-lib` workspace."""
        return self.archetype == ArchetypeName.PYTHON_LIB

    @property
    def is_web(self) -> bool:
        """Whether the repository has an API member: `python-web-api` or `python-web-app`."""
        return self.archetype in {
            ArchetypeName.PYTHON_WEB_API,
            ArchetypeName.PYTHON_WEB_APP,
        }

    @property
    def is_web_app(self) -> bool:
        """Whether the repository is a `python-web-app`."""
        return self.archetype == ArchetypeName.PYTHON_WEB_APP

    @property
    def is_node_lib(self) -> bool:
        """Whether the repository is a `node-lib`."""
        return self.archetype == ArchetypeName.NODE_LIB

    @property
    def is_docs_site(self) -> bool:
        """Whether the repository is a `docs-site`."""
        return self.archetype == ArchetypeName.DOCS_SITE

    @property
    def docs_packages(self) -> tuple[str, ...]:
        """The member directories the docs site covers: `packages` for `python-lib`."""
        return self.packages if self.is_workspace else ()

    @property
    def packages(self) -> tuple[str, ...]:
        """Workspace member directories: `packages` for `python-lib`, `(api_dir,)`
        for a web archetype, empty otherwise — so every per-member code path
        that already exists applies to a web archetype's one member."""
        settings = self.settings
        if isinstance(settings, ApiPart):
            return (settings.api_dir,)
        if isinstance(settings, PackagesPart):
            return tuple(settings.packages)
        return ()

    def module_for(self, package: str) -> str:
        """The import module of workspace member *package* (a path in `packages`)."""
        settings = self.settings
        if isinstance(settings, PackagesPart) and package in settings.modules:
            return settings.modules[package]
        return module_name(Path(package).name)

    @property
    def raw_imports(self) -> tuple[str, ...]:
        """File globs the archetype's table lets import a replaced module."""
        settings = self.settings
        if isinstance(settings, RawImportsPart):
            return tuple(settings.raw_imports)
        return ()

    @property
    def module(self) -> str:
        """The import module of a single-package repository: the declared one,
        else the repository name with `-` as `_`."""
        settings = self.settings
        declared = settings.module if isinstance(settings, ModulePart) else None
        return declared or module_name(self.name)

    @property
    def import_contracts(self) -> str:
        """`own` when a `python-lib` repo writes its own import contracts, else `kiln`."""
        settings = self.settings
        return (
            settings.import_contracts if isinstance(settings, LibSettings) else "kiln"
        )

    @property
    def backend(self) -> str | None:
        """The chosen backend framework, for a web archetype. `None` otherwise."""
        settings = self.settings
        return settings.backend if isinstance(settings, ApiPart) else None

    @property
    def frontend(self) -> str | None:
        """The chosen frontend, for `python-web-app`. `None` otherwise."""
        settings = self.settings
        return settings.frontend if isinstance(settings, WebPart) else None

    @property
    def release_group(self) -> str:
        """`independent` when a `node-lib` releases each project on its own, else `fixed`."""
        settings = self.settings
        if isinstance(settings, NodeReleasePart):
            return settings.release_group
        return "fixed"

    @property
    def api_dir(self) -> str | None:
        """The API member's directory, for a web archetype. `None` otherwise."""
        settings = self.settings
        return settings.api_dir if isinstance(settings, ApiPart) else None

    @property
    def web_dir(self) -> str | None:
        """The frontend's directory, for `python-web-app`. `None` otherwise."""
        settings = self.settings
        return settings.web_dir if isinstance(settings, WebPart) else None

    @property
    def api_package(self) -> str | None:
        """The API member's distribution name, for a web archetype. `None` otherwise."""
        return f"{self.name}-api" if self.is_web else None

    @property
    def api_module(self) -> str | None:
        """The API member's import module, for a web archetype. `None` otherwise."""
        package = self.api_package
        return module_name(package) if package is not None else None

    @property
    def web_project(self) -> str | None:
        """The frontend's Nx project name, for `python-web-app`. `None` otherwise."""
        return WEB_PROJECT if self.web_dir else None

    def to_document(self) -> dict[str, Any]:
        """The config as a TOML-ready mapping, defaults included."""
        return self.document.model_dump(by_alias=True, exclude_none=True, mode="json")
