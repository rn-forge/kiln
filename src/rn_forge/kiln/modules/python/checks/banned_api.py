"""`banned-api` — the TID251 keys in `pyproject.toml` match the replacement map."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.findings import Finding, Severity

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.python import bans

__all__ = ["CODE", "NAME", "check"]

NAME = "banned-api"
CODE = "banned-api"


def check(config: KilnConfig, root: Path) -> list[Finding]:
    """One error per pyproject.toml whose TID251 keys differ from the map."""
    return [
        Finding(
            f"{CODE}.stale",
            Severity.ERROR,
            f"`{path.as_posix()}`'s TID251 keys differ from the replacement map "
            "— run `task kiln:apply`",
            path=path.as_posix(),
        )
        for path in bans.reconcile(root, config, write=False)
    ]
