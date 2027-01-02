"""The `docs` dependency group the root `pyproject.toml` carries."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rn_forge.kiln.config import KilnConfig

__all__ = ["docs_group"]

_DOCS_GROUP = [
    "mdformat>=1.0.0",
    "mdformat-front-matters>=2.0.0",
    "mdformat-gfm>=0.4",
    "mdformat-mkdocs>=5.3.0",
]
"""The `docs` dependency group's shared entries, present for every repository."""
_DOCS_GROUP_MKDOCS = ["mkdocs-material>=9.6", "mkdocstrings[python]>=0.30"]
"""Added to the `docs` group beside the shared entries."""
_DOCS_GROUP_MKDOCS_LIB = [
    "mkdocs-material>=9.6",
    "mkdocs-monorepo-plugin>=1.1",
    "mkdocstrings[python]>=0.30",
]
"""`_DOCS_GROUP_MKDOCS` plus the monorepo plugin, for `python-lib`, which
includes each package's site."""
_DOCS_GROUP_NO_PACKAGE = ["mkdocs-material>=9.6"]
"""Added to the `docs` group beside the shared entries for an archetype with no
Python product, whose site documents no Python API."""


def docs_group(config: KilnConfig) -> list[str]:
    """The `docs` dependency group `kiln new` writes for *config*, entry by entry."""
    if not config.manifest.python_product:
        return [*_DOCS_GROUP, *_DOCS_GROUP_NO_PACKAGE]
    mkdocs_group = (
        _DOCS_GROUP_MKDOCS_LIB
        if config.manifest.layout == "workspace"
        else _DOCS_GROUP_MKDOCS
    )
    return [*_DOCS_GROUP, *mkdocs_group]
