"""The `core` module: the `.rn-forge/kiln/` umbrella, the config manager and the apply cycle."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from rn_forge.kiln.modules.base import Option
from rn_forge.kiln.modules.core.tooling import CORE_TOOLS

if TYPE_CHECKING:
    from rn_forge.commons.generation import Artifact

    from rn_forge.kiln.config import KilnConfig

__all__ = ["CORE", "CoreModule"]


class CoreModule:
    """The `core` module. Its config is the root `[repository]` table."""

    name = "core"

    def options(self) -> Sequence[Option]:
        """The `kiln new` flags this module adds."""
        return (
            Option(
                "archetype", "repository.archetype", "The archetype the repo asserts."
            ),
        )

    def artifacts(self, config: KilnConfig, root: Path) -> Sequence[Artifact]:
        """`.editorconfig`, `.mdformat.toml`, `.taplo.toml`, the workspace file and the `.gitignore` block."""
        del root
        # Imported here: rendering loads Jinja, which `kiln doctor` must not.
        from rn_forge.kiln.modules.core import artifacts

        return artifacts.render(config)

    def tool_dependencies(self, config: KilnConfig) -> Mapping[str, Sequence[str]]:
        """The root `pyproject.toml` dependency groups this module needs."""
        del config
        return {"dev": CORE_TOOLS}


CORE = CoreModule()
