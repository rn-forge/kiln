"""Retire `repository.lifecycle`.

Only the `python-tool` archetype installs itself now. The conversion runs on the
raw document before it is validated: `lifecycle = false` is dropped, and
`lifecycle = true` on `python-app` becomes the `python-tool` archetype. `true` on
any other archetype is refused.

Remove it once every adopter has run `kiln apply` or `kiln upgrade` with a kiln
that has it: that run writes the file without the key, so the conversion finds
nothing to do.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.constants import ArchetypeName

__all__ = ["convert"]

_TOOL_SOURCES = (ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL)


def convert(document: Mapping[str, Any]) -> dict[str, Any]:
    """*document* without `repository.lifecycle`; refuses `true` unless it means `python-tool`."""
    repository = document.get("repository")
    if not isinstance(repository, Mapping) or "lifecycle" not in repository:
        return dict(document)
    table = dict(cast(Mapping[str, Any], repository))
    if table.pop("lifecycle") is not False:
        archetype = table.get("archetype")
        if archetype in _TOOL_SOURCES:
            table["archetype"] = ArchetypeName.PYTHON_TOOL.value
        else:
            raise AppException(
                "{}: repository.lifecycle = true is no longer a setting; only the python-tool archetype installs itself",
                "config.toml",
            )
    return {**document, "repository": table}
