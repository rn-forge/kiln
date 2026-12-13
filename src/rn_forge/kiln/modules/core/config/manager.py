"""Loading and validating `config.toml`, and building a new one.

`load` reads only the committed file. `resolve` builds a new config from kiln's
defaults, a starting file and flags, and keeps only the values that differ from
the defaults.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentError, DocumentUtils
from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.runtime.console import console

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import SECTION_OWNERS, ConfigDocument, KilnConfig
from rn_forge.kiln.constants import CONFIG_PATH, ArchetypeName
from rn_forge.kiln.modules.base import KilnModule, ModuleRegistry
from rn_forge.kiln.modules.core.config.schema import SCHEMA_VERSION, RepositoryConfig
from rn_forge.kiln.modules.registry import builtin

__all__ = ["ConfigManager", "read_start"]


class ConfigManager:
    """Loads and resolves configs against the modules *registry* holds."""

    def __init__(self, registry: ModuleRegistry | None = None) -> None:
        self._registry = registry or builtin()

    def modules_for(self, config: KilnConfig) -> tuple[KilnModule, ...]:
        """The modules *config*'s archetype enables, in apply order."""
        return self._registry.for_archetype(archetypes.load(config.archetype))

    def load(self, root: Path, *, allow_schema_upgrade: bool = False) -> KilnConfig:
        """Read and validate *root*'s committed config.

        A `schema_version` older than this kiln's is not refused outright —
        `kiln upgrade`'s own contract (the config lifecycle) is that the
        *next* load only **warns**, so long as the document still validates.
        Only a document that no longer validates is refused. Either way the
        message names `task kiln:upgrade`, which loads with
        `allow_schema_upgrade=True`: an older document is then validated
        without a warning and carries this kiln's `schema_version`.

        Raises:
            AppException: The file is missing or unparseable, needs a newer
                kiln, or (once composed against the current schema) still
                fails :meth:`validate`.
        """
        label = CONFIG_PATH.as_posix()
        document = _read_config(root)
        declared = document.get("schema_version")
        if allow_schema_upgrade:
            config = self.validate(document, source=label, allow_schema_upgrade=True)
            if isinstance(declared, int) and declared < SCHEMA_VERSION:
                upgraded = config.document.model_copy(
                    update={"schema_version": SCHEMA_VERSION}
                )
                return KilnConfig(upgraded)
            return config
        if isinstance(declared, int) and declared < SCHEMA_VERSION:
            try:
                config = self.validate(
                    document, source=label, allow_schema_upgrade=True
                )
            except AppException as invalid:
                raise AppException("{} — run `task kiln:upgrade`", invalid) from invalid
            console.warning(
                "{}: schema_version is {}, and this kiln understands {} — "
                "run `task kiln:upgrade`",
                label,
                declared,
                SCHEMA_VERSION,
            )
            return config
        return self.validate(document, source=label)

    def validate(
        self,
        document: Mapping[str, Any],
        *,
        source: str,
        allow_schema_upgrade: bool = False,
    ) -> KilnConfig:
        """Validate *document* against this kiln's schema for its archetype.

        Args:
            allow_schema_upgrade: Skip the refusal for a document written for
                an older `schema_version` than this kiln's — `kiln upgrade`
                passes this through :meth:`load`. A newer schema is
                always refused: there is no downgrading.

        Raises:
            AppException: *document* declares a schema version other than this
                kiln's (unless *allow_schema_upgrade* and it is older), names
                an unknown archetype, sets a `ci.release` its archetype
                cannot take, or fails the schema — in which case
                every failing key is named by its dotted path.
        """
        declared = document.get("schema_version")
        if isinstance(declared, int) and declared != SCHEMA_VERSION:
            if declared > SCHEMA_VERSION:
                raise AppException(
                    "{}: schema_version {} needs a newer kiln — this kiln "
                    "understands schema_version {}; upgrade kiln",
                    source,
                    declared,
                    SCHEMA_VERSION,
                )
            if not allow_schema_upgrade:
                raise AppException(
                    "{}: schema_version is {}, and this kiln understands {} — "
                    "run `task kiln:upgrade`",
                    source,
                    declared,
                    SCHEMA_VERSION,
                )

        name = DictUtils.get(dict(document), "repository.archetype")
        if not isinstance(name, str):
            ConfigDocument.parse(document, source=source)
            raise AppException("{}: [repository] declares no archetype", source)

        archetypes.load(name)
        foreign = [
            key for key in DictUtils.get_mapping(document, "archetype") if key != name
        ]
        if foreign:
            raise AppException(
                "{}: [archetype.{}] belongs to a different archetype than {!r}",
                source,
                foreign[0],
                name,
            )
        config = KilnConfig(ConfigDocument.parse(document, source=source))
        if config.is_docs_site:
            refused = [
                key
                for key, bad in (
                    ("docs.profile", config.docs_profile != "mkdocs"),
                    ("ci.sonar", config.ci.sonar),
                )
                if bad
            ]
            if refused:
                raise AppException(
                    '{}: {} — a docs-site takes only `docs.profile = "mkdocs"` '
                    "and `ci.sonar = false`",
                    source,
                    ", ".join(f"{key} is not allowed" for key in refused),
                )
        try:
            config.release  # noqa: B018 - reading it is the check
        except ValueError as error:
            raise AppException("{}: {}", source, error) from error
        return config

    def resolve(
        self, *, flags: Mapping[str, Any], start: Mapping[str, Any] | None = None
    ) -> KilnConfig:
        """Resolve a new config: kiln's defaults, then *start*, then *flags*.

        Args:
            flags: Values given on the command line, as a nested mapping.
            start: The starting choices from a local file, if any.

        Raises:
            AppException: The result is invalid.
        """
        layers: list[tuple[str, Mapping[str, Any]]] = []
        if start is not None:
            layers.append(("start", start))
        layers.append(("flags", flags))
        merged = DictUtils.merge_layers(("defaults", self._defaults(layers)), *layers)
        config = self.validate(merged.config, source="the resolved config")
        sparse = config.document.model_dump(
            by_alias=True, exclude_defaults=True, mode="json"
        )
        return self.validate(sparse, source="the resolved config")

    def _defaults(
        self, layers: Sequence[tuple[str, Mapping[str, Any]]]
    ) -> dict[str, Any]:
        """kiln's layer: the schema version and every enabled section's defaults."""
        defaults: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "repository": {
                name: field.default
                for name, field in RepositoryConfig.model_fields.items()
                if not field.is_required()
            },
        }
        names = [
            DictUtils.get(dict(layer), "repository.archetype") for _, layer in layers
        ]
        name = next((n for n in reversed(names) if isinstance(n, str)), None)
        if name not in archetypes.shipped():
            return defaults  # validation reports the archetype
        if name == ArchetypeName.PYTHON_TOOL:
            defaults["repository"]["lifecycle"] = True
        for section in SECTION_OWNERS:
            factory = ConfigDocument.model_fields[section].default_factory
            defaults[section] = cast(Callable[[], BaseModel], factory)().model_dump(
                by_alias=True, exclude_none=True, mode="json"
            )
        if name in {ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP}:
            from rn_forge.kiln.modules.python.config import WebApiConfig, WebAppConfig

            model = (
                WebApiConfig if name == ArchetypeName.PYTHON_WEB_API else WebAppConfig
            )
            defaults["archetype"] = {
                name: model().model_dump(by_alias=True, exclude_none=True, mode="json")
            }
        return defaults


def read_start(config: str) -> dict[str, Any]:
    """Read the local `config.toml` (or the directory holding one) *config* names.

    Raises:
        AppException: *config* is a git source, or cannot be read.
    """
    if config.startswith("git+"):
        raise AppException(
            "new.config-local: --config takes a local config.toml; {} is a git source",
            config,
        )
    path = Path.cwd() / config
    try:
        return DocumentUtils.read(path / "config.toml" if path.is_dir() else path)
    except (OSError, DocumentError) as error:
        raise AppException("new.config: {}: {}", config, error) from error


def _read_config(root: Path) -> dict[str, Any]:
    path = root / CONFIG_PATH
    label = CONFIG_PATH.as_posix()
    if not path.exists():
        raise AppException("{}: not found — this is not a kiln repo", label)
    try:
        return DocumentUtils.read(path)
    except DocumentError as invalid:
        raise AppException("{}: is not valid TOML — {}", label, invalid) from invalid
