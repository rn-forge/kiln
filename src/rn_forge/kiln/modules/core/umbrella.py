"""The `.rn-forge/kiln/` umbrella: finding a repo's root."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.paths import PathUtils

from rn_forge.kiln.constants import CONFIG_PATH

__all__ = [
    "STATE_SCHEMA_VERSION",
    "find_root",
]

STATE_SCHEMA_VERSION = "1"


def find_root(start: Path) -> Path:
    """The nearest ancestor of *start*, itself included, holding a kiln config.

    Raises:
        AppException: No ancestor holds one.
    """
    return PathUtils.find_root(start, markers=(CONFIG_PATH,), fallback="raise")
