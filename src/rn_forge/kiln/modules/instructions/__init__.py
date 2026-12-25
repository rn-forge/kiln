"""The `instructions` module: its artifacts, and the rules it owns."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from rn_forge.kiln.modules.base import Option

if TYPE_CHECKING:
    from rn_forge.commons.generation import Artifact

    from rn_forge.kiln.config import KilnConfig
    from rn_forge.kiln.modules.base import PublicTask

__all__ = ["InstructionsModule"]


class InstructionsModule:
    """The `instructions` module."""

    name = "instructions"

    def __init__(self, public_tasks: Callable[[KilnConfig], list[PublicTask]]) -> None:
        self._public_tasks = public_tasks

    def options(self) -> Sequence[Option]:
        """The `kiln new` flags this module adds."""
        return ()

    def artifacts(self, config: KilnConfig, root: Path) -> Sequence[Artifact]:
        """Render the kiln block in `AGENTS.md` and `.rn-forge/kiln/standard.md`."""
        del root
        # Imported here so importing a module object never loads jinja2.
        from rn_forge.kiln.modules.instructions import artifacts

        return artifacts.render(config, self._public_tasks)

    def tool_dependencies(self, config: KilnConfig) -> Mapping[str, Sequence[str]]:
        """The root `pyproject.toml` dependency groups this module needs."""
        del config
        return {}
