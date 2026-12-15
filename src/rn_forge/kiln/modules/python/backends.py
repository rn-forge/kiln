"""What each API backend renders: one row per backend kiln knows."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["BACKENDS", "Backend"]


@dataclass(frozen=True, slots=True)
class Backend:
    """One API backend and what kiln renders for it."""

    name: str
    client: bool
    """A generated TypeScript client (`web:client`, `openapi-ts`) comes from its OpenAPI schema."""
    starter: bool
    """kiln seeds a starter API (`app.py` and its tests)."""
    framework_edge: bool
    """The import contracts and architecture records treat the framework as an edge module."""
    manage_py: bool
    """It runs through `manage.py`: `api:dev` uses `runserver`, and there is an `api:migrate` task."""


BACKENDS: dict[str, Backend] = {
    "fastapi": Backend(
        "fastapi", client=True, starter=True, framework_edge=True, manage_py=False
    ),
    "django": Backend(
        "django", client=False, starter=False, framework_edge=False, manage_py=True
    ),
}
