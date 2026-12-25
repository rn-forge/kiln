"""The JSON reader, the one reader of a `package.json`, and the dependency fields that publish."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

DEPENDENCY_FIELDS = ("dependencies", "peerDependencies", "optionalDependencies")


def parse_json(text: str | bytes) -> Any:
    """Return the value of the JSON document `text`.

    Raises:
        ValueError: When it is not JSON.
    """
    return json.loads(text)


def read_json(path: Path) -> Any:
    """Return the value of the UTF-8 JSON file at `path`, of any type.

    Raises:
        OSError: When the file cannot be read.
        ValueError: When it is not UTF-8 or not JSON.
    """
    return parse_json(path.read_text(encoding="utf-8"))


def read(directory: Path) -> dict[str, Any]:
    """Return `directory/package.json` as an object.

    Raises:
        OSError: When the file cannot be read.
        ValueError: When it is not JSON, or not a JSON object.
    """
    path = directory / "package.json"
    data = read_json(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: not a JSON object")  # noqa: TRY004
    return cast("dict[str, Any]", data)
