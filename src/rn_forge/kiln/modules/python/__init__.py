"""The `python` module: its artifacts, and the rules it owns."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from rn_forge.kiln.modules.base import Option

if TYPE_CHECKING:
    from rn_forge.commons.generation import Artifact

    from rn_forge.kiln.config import KilnConfig

__all__ = ["PYTHON", "PythonModule"]


class PythonModule:
    """The `python` module."""

    name = "python"

    def options(self) -> Sequence[Option]:
        """The `kiln new` flags this module adds."""
        return (
            Option(
                "backend",
                "archetype.backend",
                "The backend framework: fastapi or django (web archetypes only).",
            ),
        )

    def artifacts(self, config: KilnConfig, root: Path) -> Sequence[Artifact]:
        """Render `.importlinter`, and the seeded starter source, for *config*."""
        # Imported here so importing a module object never loads jinja2.
        from rn_forge.kiln.modules.python import artifacts, starter

        return [*artifacts.render(config), *starter.render(config, root)]

    def starters(self, config: KilnConfig, root: Path) -> Sequence[str]:
        """The paths in :meth:`artifacts` that are starter source."""
        from rn_forge.kiln.modules.python import starter

        return [a.path for a in starter.render(config, root)]

    def tool_dependencies(self, config: KilnConfig) -> Mapping[str, Sequence[str]]:
        """The root `pyproject.toml` dependency groups this module needs."""
        from rn_forge.kiln.modules.python.pyproject import PYTHON_TOOLS

        dev = [*PYTHON_TOOLS]
        if config.manifest.layout == "workspace":
            dev.append("coverage[toml]>=7.6")
        return {"dev": dev}


PYTHON = PythonModule()
