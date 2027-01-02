"""What each frontend renders: one row per frontend kiln knows."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["FRONTENDS", "Frontend"]


@dataclass(frozen=True, slots=True)
class Frontend:
    """One frontend and what kiln renders for it."""

    name: str
    scaffold: bool
    """kiln can scaffold its workspace."""
    starter: bool
    """kiln seeds a starter page that calls the API."""


FRONTENDS: dict[str, Frontend] = {
    "angular": Frontend("angular", scaffold=True, starter=True),
    "react": Frontend("react", scaffold=False, starter=False),
    "svelte": Frontend("svelte", scaffold=False, starter=False),
}
