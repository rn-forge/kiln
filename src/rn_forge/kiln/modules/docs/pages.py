"""Which files of a docs directory are content pages, and what a nav names."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, cast

from rn_forge.commons.findings import Finding

from rn_forge.kiln.modules.docs.findings import error
from rn_forge.kiln.modules.docs.policy import KEBAB_NAME

__all__ = [
    "content_pages",
    "is_content_page",
    "kebab_findings",
    "nav_pages",
    "shipping_pages",
]


def is_content_page(path: Path) -> bool:
    """Whether *path* is a page that is neither an `index.md` nor `_`-prefixed."""
    return path.name != "index.md" and not path.name.startswith("_")


def content_pages(directory: Path) -> list[Path]:
    """The content pages directly in *directory*, sorted."""
    return sorted(p for p in directory.glob("*.md") if is_content_page(p))


def shipping_pages(
    root: Path, skip: Callable[[Path], bool] = lambda path: False
) -> list[Path]:
    """Every `*.md` under *root*, sorted, except `_` pages and those *skip* names."""
    return sorted(
        path
        for path in root.rglob("*.md")
        if not path.name.startswith("_") and not skip(path)
    )


def kebab_findings(paths: Iterable[Path]) -> list[Finding]:
    """`docs.kebab-case` for each path whose name is not kebab-case."""
    return [
        error("kebab-case", path, "not kebab-case")
        for path in paths
        if not KEBAB_NAME.match(path.name)
    ]


def nav_pages(nav: object) -> list[str]:
    """Every string leaf of a nav tree, in order."""
    if isinstance(nav, str):
        return [nav]
    if isinstance(nav, dict):
        return [
            page for v in cast(dict[str, Any], nav).values() for page in nav_pages(v)
        ]
    if isinstance(nav, list):
        return [page for v in cast(list[Any], nav) for page in nav_pages(v)]
    return []
