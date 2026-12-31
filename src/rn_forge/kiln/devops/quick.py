"""The pytest filter `task validate:quick` uses to leave out slow tests."""

from __future__ import annotations

import shlex
from collections.abc import Sequence
from pathlib import Path

from rn_forge.kiln.devops import uv


def _addopts(directory: Path) -> list[str]:
    """Return the `addopts` of the first `pyproject.toml` pytest would use."""
    for folder in (directory, *directory.parents):
        if (folder / uv.MANIFEST).is_file():
            table = uv.read_manifest(folder).get("tool", {}).get("pytest", {})
            options = table.get("ini_options", table)
            if options:
                addopts = options.get("addopts", [])
                return shlex.split(addopts) if isinstance(addopts, str) else addopts
    return []


def marker_filter(directory: Path, arguments: Sequence[str] = ()) -> str:
    """Return the `-m` expression that leaves out the tests marked `slow` as well.

    pytest obeys only the last `-m`, so the one in force, from `arguments` or
    else from `addopts`, becomes part of the result.
    """
    chosen = ""
    words = [*_addopts(directory.resolve()), *arguments]
    for index, word in enumerate(words):
        if word == "-m":
            chosen = " ".join(words[index + 1 : index + 2])
        elif word.startswith("-m"):
            chosen = word.removeprefix("-m")
    return f"({chosen}) and not slow" if chosen else "not slow"
