"""Comment out the config keys kiln's defaults supplied and nobody changed.

A repository applied by an older kiln has a dense `config.toml`, with every key
active, and a `config_provenance` record in `state.json`. A key the record
attributes to kiln's defaults, still holding that default and unchanged in the
file, is deleted from the document, so the config renders it commented and it
follows kiln from then on. Every other key stays active.

Remove it once every adopter's `state.json` lists `sparse_config`.
"""

from __future__ import annotations

from typing import Any, cast

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln.constants import CONFIG_PATH, STATE_PATH
from rn_forge.kiln.migrations.base import Context, Migrated, Writes
from rn_forge.kiln.modules.core.config import catalog
from rn_forge.kiln.modules.core.config.manager import ConfigManager

__all__ = ["migrate", "writes"]

_FORMER_DEFAULTS = {"ci.doctor_full": "default-branch"}
"""A default kiln has since changed: a config that recorded it follows the new one."""


def writes(context: Context) -> Writes:
    """Nothing: :func:`migrate` returns a config, which the apply writes."""
    return Writes()


def migrate(context: Context) -> Migrated:
    """Comment out each recorded default key the repository left unchanged."""
    # The package's __init__ imports this module, so a module-level import cycles.
    from rn_forge.kiln import migrations

    state_path = context.root / STATE_PATH
    if not state_path.is_file():
        return Migrated()
    metadata = DictUtils.get_mapping(DocumentUtils.read(state_path), "metadata")
    recorded = metadata.get("config_provenance")
    if not isinstance(recorded, dict):
        return Migrated()
    provenance = cast(dict[str, Any], recorded)
    old = f"archetype.{context.config.archetype}."
    entries = {
        path.replace(old, "archetype.", 1): cast(dict[str, Any], entry)
        for path, entry in provenance.items()
        if isinstance(entry, dict)
    }
    committed = migrations.convert(DocumentUtils.read(context.root / CONFIG_PATH))
    defaults = {
        spec.path: spec.default
        for spec in catalog.for_archetype(context.config.archetype)
        if spec.default is not None
    }
    dropped = [
        path
        for path, entry in entries.items()
        if entry.get("layer") == "defaults"
        and path in defaults
        and entry.get("value") is not None
        and entry.get("value") in (defaults[path], _FORMER_DEFAULTS.get(path))
        and DictUtils.get(committed, path) == entry.get("value")
    ]
    if not dropped:
        return Migrated()
    for path in dropped:
        _remove(committed, path)
    config = ConfigManager().validate(
        committed, source=CONFIG_PATH.as_posix(), allow_schema_upgrade=True
    )
    return Migrated(config=config, commented=tuple(dropped))


def _remove(document: dict[str, Any], path: str) -> None:
    *parents, key = path.split(".")
    table = document
    for part in parents:
        table = table[part]
    del table[key]
