"""The one reader of a `package.json`, and the dependency fields that publish."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

DEPENDENCY_FIELDS = ("dependencies", "peerDependencies", "optionalDependencies")


def read(directory: Path) -> dict[str, Any]:
    """Return `directory/package.json` as an object.

    Raises:
        OSError: When the file cannot be read.
        ValueError: When it is not JSON, or not a JSON object.
    """
    data = json.loads((directory / "package.json").read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{directory / 'package.json'}: not a JSON object")  # noqa: TRY004
    return cast("dict[str, Any]", data)
