"""Lift `[archetype.<name>]` into `[archetype]`.

An older kiln wrote the archetype's settings in a table named for the
archetype. The conversion runs on the raw document before it is validated, so
an old `config.toml` loads, and `kiln apply` writes it back flat.

Remove it once every adopter has run `kiln apply` or `kiln upgrade` with a kiln
that has it: that run writes the table flat, so the conversion finds nothing to
do.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

__all__ = ["convert"]


def convert(document: Mapping[str, Any]) -> dict[str, Any]:
    """*document* with `[archetype.<its archetype>]` lifted into `[archetype]`."""
    converted = dict(document)
    repository = document.get("repository")
    name = (
        cast(Mapping[str, Any], repository).get("archetype")
        if isinstance(repository, Mapping)
        else None
    )
    table = document.get("archetype")
    if isinstance(name, str) and isinstance(table, Mapping):
        settings = cast(Mapping[str, Any], table)
        named = settings.get(name)
        if isinstance(named, Mapping):
            converted["archetype"] = {
                **{key: value for key, value in settings.items() if key != name},
                **cast(Mapping[str, Any], named),
            }
    return converted
