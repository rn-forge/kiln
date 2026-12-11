"""Generate `mkdocs.yml` navigation from `docs/_areas.yml` and the docs tree.

Pages are ordered with `index.md` first and untitled, so that
`navigation.indexes` makes it the section's page, followed by its linked pages
in link order, then all remaining pages alphabetically.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln.modules.core.derived import NAV_BLOCK
from rn_forge.kiln.modules.docs import parsed
from rn_forge.kiln.modules.docs.areas import Area, load_areas
from rn_forge.kiln.modules.docs.pages import content_pages
from rn_forge.kiln.modules.docs.parsed import range_label, title_markup
from rn_forge.kiln.modules.docs.work import FEATURE_FILE, feature_sort_key

__all__ = [
    "NAV_BLOCK",
    "build_nav",
    "page_title",
    "update_nav",
]

ACRONYMS = {"adr": "ADR", "api": "API", "cli": "CLI", "ci": "CI", "id": "ID"}
"""Filename words that are capitalised rather than title-cased."""


def title_from_filename(name: str) -> str:
    """Turn ``task-cli-api.md`` into ``Task CLI API``."""
    stem = name.removesuffix(".md")
    return " ".join(
        ACRONYMS.get(word.lower(), word.capitalize()) for word in stem.split("-")
    )


def page_title(path: Path) -> str:
    """The text of *path*'s first level-1 heading, else its filename's title."""
    return title_markup(path.read_text(encoding="utf-8")) or title_from_filename(
        path.name
    )


def _linked_order(index_path: Path) -> list[str]:
    if not index_path.exists():
        return []
    return [
        link.partition("#")[0]
        for link in parsed.local_links(index_path.read_text(encoding="utf-8"))
        if link.partition("#")[0].endswith(".md")
    ]


def _children_entries(docs_root: Path, area_key: str) -> list[tuple[str | None, str]]:
    area_dir = docs_root / area_key
    index_path = area_dir / "index.md"

    ordered: list[str] = []
    if index_path.exists():
        ordered.append(f"{area_key}/index.md")
    for link in _linked_order(index_path):
        rel = link if link.startswith(f"{area_key}/") else f"{area_key}/{link}"
        target = (docs_root / rel).resolve()
        inside = area_dir.resolve() in target.parents
        if inside and target.exists() and rel not in ordered:
            ordered.append(rel)
    for page in sorted(area_dir.glob("*.md")):
        rel = f"{area_key}/{page.name}"
        if page.name == "index.md" or page.name.startswith("_") or rel in ordered:
            continue
        ordered.append(rel)

    return [
        (None if rel == f"{area_key}/index.md" else page_title(docs_root / rel), rel)
        for rel in ordered
    ]


NavEntry = dict[str, "str | list[str | NavEntry]"]
"""One mkdocs nav entry: a title mapped to a page path or to nested entries."""

PACKAGES_AREA = Area(key="packages", title="Packages", nav="include")
"""The area kiln derives for a `python-lib`'s packages when `_areas.yml` has none."""


_RANGE_DIR_RE = re.compile(r"^E(\d+)-E(\d+)$")
_EPIC_DIR_RE = re.compile(r"^E(\d+)-")


def _epic_entry(docs_root: Path, epic_dir: Path) -> NavEntry:
    def rel(page: Path) -> str:
        return page.relative_to(docs_root).as_posix()

    index = epic_dir / "index.md"
    title = page_title(index)
    others = content_pages(epic_dir)
    features = sorted(
        (p for p in others if FEATURE_FILE.match(p.name)), key=feature_sort_key
    )
    rest = sorted((p for p in others if p not in features), key=lambda p: p.name)
    children: list[str | NavEntry] = [rel(index)]
    children.extend({page_title(p): rel(p)} for p in [*features, *rest])
    return {title: children}


def _work_entry(docs_root: Path, area: Area) -> NavEntry:
    area_dir = docs_root / area.key
    items: list[str | NavEntry] = []
    if (area_dir / "index.md").exists():
        items.append(f"{area.key}/index.md")
    epic_list = area_dir / "epics" / "index.md"
    if epic_list.exists():
        items.append({page_title(epic_list): f"{area.key}/epics/index.md"})
    ranges: dict[tuple[int, int], list[str | NavEntry]] = {}
    epics_dir = area_dir / "epics"
    range_dirs = sorted(
        (
            (int(match.group(1)), int(match.group(2)), path)
            for path in (epics_dir.iterdir() if epics_dir.is_dir() else ())
            if path.is_dir() and (match := _RANGE_DIR_RE.match(path.name))
        ),
        key=lambda triple: triple[:2],
    )
    for lo, hi, range_dir in range_dirs:
        epic_dirs = sorted(
            (
                (int(match.group(1)), path)
                for path in range_dir.glob("E*-*")
                if path.is_dir()
                and (path / "index.md").exists()
                and (match := _EPIC_DIR_RE.match(path.name))
            ),
            key=lambda pair: pair[0],
        )
        for _, path in epic_dirs:
            ranges.setdefault((lo, hi), []).append(_epic_entry(docs_root, path))
    items.extend({range_label(*span): ranges[span]} for span in sorted(ranges))
    items.extend(
        {page_title(p): f"{area.key}/{p.name}"} for p in content_pages(area_dir)
    )
    ideas_index = area_dir / "ideas" / "index.md"
    if ideas_index.exists():
        pages: list[str | NavEntry] = [
            {page_title(p): f"{area.key}/ideas/{p.name}"}
            for p in content_pages(area_dir / "ideas")
        ]
        items.append({page_title(ideas_index): [f"{area.key}/ideas/index.md", *pages]})
    return {area.title: items}


def _area_entry(
    docs_root: Path, area: Area, packages: Sequence[str] = ()
) -> NavEntry | None:
    """The nav entry for *area*, or ``None`` when it contributes nothing."""
    if area.nav == "include":
        if not packages:
            return None
        return {
            area.title: [{Path(p).name: f"!include {p}/mkdocs.yml"} for p in packages]
        }
    area_dir = docs_root / area.key
    if (area.optional or area.generated) and not area_dir.is_dir():
        return None
    if area.nav == "work":
        return _work_entry(docs_root, area)
    if area.nav == "index-only":
        return {area.title: f"{area.key}/index.md"}
    entries = _children_entries(docs_root, area.key)
    if not entries:
        return None
    return {
        area.title: [rel if title is None else {title: rel} for title, rel in entries]
    }


def _with_packages(areas: list[Area]) -> list[Area]:
    """*areas*, plus kiln's `Packages` area after `guides` when none declares one.

    An `include` area in `_areas.yml` overrides the title and position. With no
    `guides` area the derived one goes first.
    """
    if any(area.nav == "include" for area in areas):
        return areas
    after = next((i + 1 for i, area in enumerate(areas) if area.key == "guides"), 0)
    return [*areas[:after], PACKAGES_AREA, *areas[after:]]


def build_nav(docs_root: str | Path, packages: Sequence[str] = ()) -> str:
    """Render the derived nav's body for the docs tree at *docs_root*."""
    docs_root = Path(docs_root)
    nav: list[NavEntry] = [{"Home": "index.md"}]
    nav.extend(
        entry
        for area in _with_packages(load_areas(docs_root))
        if (entry := _area_entry(docs_root, area, packages)) is not None
    )
    # Dashes two in under ``nav:``, nested lists four in from their parent's:
    # the layout the YAML formatter gives.
    serialized = YamlUtils.serialize(
        nav,
        width=sys.maxsize,
        map_indent=2,
        sequence_indent=4,
        sequence_dash_offset=2,
    )
    return "".join(f"{line}\n" if line else "\n" for line in serialized.splitlines())


def update_nav(
    mkdocs_path: str | Path, docs_root: str | Path, packages: Sequence[str] = ()
) -> tuple[str, bool]:
    """Return `mkdocs.yml`'s new text and whether it differs from what is on disk.

    Writes nothing — the caller decides whether this is a check or a rewrite.

    Raises:
        AppException: The nav's markers are missing or malformed.
    """
    mkdocs_path = Path(mkdocs_path)
    current = mkdocs_path.read_text(encoding="utf-8")
    if NAV_BLOCK.extract(current) is None:
        raise AppException(
            "{} has no {!r} / {!r} markers",
            mkdocs_path,
            NAV_BLOCK.begin.strip(),
            NAV_BLOCK.end.strip(),
        )
    updated = NAV_BLOCK.render(current, build_nav(docs_root, packages))
    return updated, updated != current
