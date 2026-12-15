"""The `docs` module: its artifacts, and the rules it owns."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from rn_forge.kiln.modules.base import Option

if TYPE_CHECKING:
    from rn_forge.commons.generation import Artifact

    from rn_forge.kiln.config import KilnConfig

__all__ = ["DOCS", "DocsModule"]


class DocsModule:
    """The `docs` module."""

    name = "docs"

    def options(self) -> Sequence[Option]:
        """The `kiln new` flags this module adds."""
        return (
            Option(
                "docs", "docs.profile", "The docs profile: mkdocs, external or none."
            ),
        )

    def artifacts(self, config: KilnConfig, root: Path) -> Sequence[Artifact]:
        """The seeded docs tree, for an `mkdocs` repo."""
        # Imported here: rendering loads Jinja, which `kiln doctor` must not.
        from rn_forge.kiln.modules.docs import artifacts

        return artifacts.render(config, root)

    def tool_dependencies(self, config: KilnConfig) -> Mapping[str, Sequence[str]]:
        """The root `pyproject.toml` dependency groups this module needs."""
        from rn_forge.kiln.modules.docs.tooling import docs_group

        return {"docs": docs_group(config)}


DOCS = DocsModule()
