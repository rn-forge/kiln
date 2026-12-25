"""`config-comments` — `config.toml` reads as kiln would write it.

Reads only `config` and the file, so it stays render-free. kiln owns the
comments above each key; a file whose text differs from a fresh render has stale
or hand-written ones, and `kiln apply` rewrites them.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.findings import Finding, Severity

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import CONFIG_PATH
from rn_forge.kiln.modules.core.config import catalog

__all__ = ["CODE", "NAME", "check"]

NAME = "config-comments"
CODE = "config-comments"


def check(config: KilnConfig, root: Path) -> list[Finding]:
    """Report a `config.toml` whose text is not what kiln would write."""
    expected = catalog.render(config, header=catalog.CONFIG_HEADER)
    actual = (root / CONFIG_PATH).read_text(encoding="utf-8")
    if actual == expected:
        return []
    return [
        Finding(
            CODE,
            Severity.ERROR,
            "config.toml is not as kiln renders it (stale or hand-written "
            "comments) — run `task kiln:apply`",
            path=CONFIG_PATH.as_posix(),
        )
    ]
