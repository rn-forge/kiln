"""Render the derived regions of the work pages."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from rn_forge.commons.text.markdown import MarkdownUtils

from rn_forge.kiln.modules.docs import links
from rn_forge.kiln.modules.docs.layout import epic_range, range_label
from rn_forge.kiln.modules.docs.work.model import (
    Epic,
    Feature,
    Release,
    Work,
    page_number,
    tag_set,
)

_COUNT_ORDER = ("Active", "New", "Closed", "Removed")
_NO_FEATURES = "—"
_PER_FEATURE = "Per feature; see the epic."


def _counts(states: Iterable[str | None]) -> str:
    """*states* as `n State` terms in board order, or the empty marker."""
    counts = Counter(states)
    return (
        " \u00b7 ".join(
            f"{counts[name]} {name}" for name in _COUNT_ORDER if counts[name]
        )
        or _NO_FEATURES
    )


def _cell(text: str) -> str:
    """*text* with its pipes escaped for a table cell."""
    return text.replace("|", "\\|")


def _story_counts(feature: Feature) -> str:
    return _counts(story.state.split(" ")[0] for story in feature.stories)


def _body(lines: list[str]) -> str:
    """The region body for *lines*, ending in a blank line."""
    return "\n".join([*lines, ""]) + "\n"


def _id_key(feature_id: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", feature_id))


def _release_rows(work: Work) -> list[str]:
    rows: list[str] = []
    for release in sorted(work.releases, key=lambda r: -r.number):
        page = release.page
        status = page.get("Status") or ""
        if finish := page.get("Finish Date"):
            status += f" ({finish})"
        features = _counts(
            f.page.get("State") for f in work.features if f.iteration == release.name
        )
        rows.append(
            f"| [{page.title}](../releases/{release.dir}/index.md) | {status} | {features} |"
        )
    return rows


@dataclass(frozen=True)
class _Item:
    """A feature or feature row with no release."""

    epic_number: int
    id: str
    file: str | None
    state: str
    tags: set[str]


def _unscheduled(work: Work) -> list[_Item]:
    """The features with no `Iteration`, then the rows whose ID has no feature file."""
    by_id = {(f.epic_dir, f.id) for f in work.features}
    items = [
        _Item(
            f.epic_number,
            f.id,
            f.page.path.name,
            f.page.get("State") or "",
            tag_set(f.page.get("Tags")),
        )
        for f in work.features
        if f.iteration is None
    ]
    # A row whose ID has a file in this epic is that feature, however linked.
    items += [
        _Item(
            epic.number,
            row.id,
            None,
            row.state,
            tag_set(row.tags) or tag_set(epic.page.get("Tags")),
        )
        for epic in work.epics
        for row in epic.rows
        if (epic.dir, row.id) not in by_id
    ]
    return items


def _section(state: str, tags: set[str]) -> str | None:
    """The backlog section for *state* and *tags*, or `None` if not listed."""
    if state == "Removed":
        return None
    if "deferred" in tags:
        return "Deferred"
    return "New" if state == "New" else None


def _add_empty_epics(work: Work, cells: dict[str, dict[int, list[str]]]) -> None:
    """Add to *cells* each `New` epic with no feature files and no rows."""
    with_files = {f.epic_number for f in work.features}
    for epic in work.epics:
        empty = epic.number not in with_files and not epic.rows
        if empty and epic.page.get("State") == "New":
            name = _section("New", tag_set(epic.page.get("Tags"))) or "New"
            cells.setdefault(name, {})[epic.number] = [_NO_FEATURES]


def _backlog(work: Work) -> dict[str, dict[int, list[str]]]:
    """Backlog cells by section (`New`, `Deferred`), then by epic number."""
    epics = {epic.number: epic for epic in work.epics}
    grouped: dict[str, dict[int, list[tuple[tuple[int, ...], str]]]] = {}
    for item in _unscheduled(work):
        name = _section(item.state, item.tags)
        if name is None:
            continue
        text = (
            f"[{item.id}](epics/{epics[item.epic_number].dir}/{item.file})"
            if item.file
            else item.id
        )
        grouped.setdefault(name, {}).setdefault(item.epic_number, []).append(
            (_id_key(item.id), text)
        )
    cells = {
        name: {
            number: [text for _, text in sorted(entries)]
            for number, entries in by_epic.items()
        }
        for name, by_epic in grouped.items()
    }
    _add_empty_epics(work, cells)
    return cells


def _backlog_table(
    name: str, cells: dict[int, list[str]], epics: dict[int, Epic]
) -> list[str]:
    """The lines of the *name* backlog section, one row for each epic in *cells*."""
    deferred = name == "Deferred"
    lines = [
        "",
        f"### {name}",
        "",
        "| Epic | Features | Entry criteria |" if deferred else "| Epic | Features |",
        "| -- | -- | -- |" if deferred else "| -- | -- |",
    ]
    for number in sorted(cells):
        epic = epics[number]
        row = f"| [{epic.page.title}](epics/{epic.dir}/index.md) | {', '.join(cells[number])} |"
        if deferred:
            criteria = epic.page.get("Entry criteria")
            row += (
                f" {_rebase_links(criteria, epic.dir) if criteria else _PER_FEATURE} |"
            )
        lines.append(row)
    return lines


def _rebase_links(cell: str, epic_dir: str) -> str:
    """Rewrite inline link targets from the epic page's frame to the board's."""

    def rewrite(target: str) -> str:
        if not target or target.startswith("#"):
            target = "index.md" + target
        return links.rebase(target, f"epics/{epic_dir}", "")

    return links.rewrite_targets(cell, rewrite)


def render_board(work: Work) -> str:
    """The body of the board region: releases, then the unscheduled backlog."""
    epics = {epic.number: epic for epic in work.epics}
    lines = [
        "",
        "## Releases",
        "",
        "| Release | Status | Features |",
        "| -- | -- | -- |",
        *_release_rows(work),
        "",
        "## Backlog",
        "",
    ]
    backlog = _backlog(work)
    if not backlog:
        lines.append("Every feature is on a release or Removed.")
    else:
        lines.append("Features with no Iteration, by State and epic.")
    for name in ("New", "Deferred"):
        if name in backlog:
            lines += _backlog_table(name, backlog[name], epics)
    return _body(lines)


def render_scope(work: Work, release: Release) -> str:
    """The body of *release*'s Scope region: the features whose `Iteration` names it."""
    features = sorted(
        (f for f in work.features if f.iteration == release.name),
        key=lambda f: (f.epic_number, _id_key(f.id)),
    )
    up = "../" * (release.dir.count("/") + 2)
    lines = ["", "| Feature | Epic | State |", "| -- | -- | -- |"]
    lines += [
        f"| [{_cell(f.page.title)}]"
        f"({up}specs/epics/{f.epic_dir}/{f.page.path.name}) "
        f"| E{f.epic_number} | {f.page.get('State') or ''} |"
        for f in features
    ]
    return _body(lines)


def _epic_row(work: Work, epic: Epic) -> str:
    state = epic.page.get("State") or ""
    if "deferred" in tag_set(epic.page.get("Tags")):
        state += " (deferred)"
    features = [f for f in work.features if f.epic_dir == epic.dir]
    counts = _counts(
        [f.page.get("State") for f in features]
        if features
        else [row.state for row in epic.rows]
    )
    releases = sorted({f.iteration for f in features if f.iteration}, key=page_number)
    return (
        f"| [{epic.page.title}]({epic.dir}/index.md) | {state} | {counts} "
        f"| {', '.join(releases) or _NO_FEATURES} |"
    )


_EPIC_HEADER = ("| Epic | State | Features | Iterations |", "| -- | -- | -- | -- |")


def _status_group(epic: Epic) -> str | None:
    state = epic.page.get("State")
    if state == "New" and "deferred" in tag_set(epic.page.get("Tags")):
        return "Deferred"
    return state if state in ("Active", "New", "Removed") else None


def render_epics(work: Work) -> str:
    """The body of the epic list region: open epics by status, then one table per range."""
    if not work.epics:
        return "\nNo epics yet.\n\n"
    lines = [
        "",
        "Jump to:",
        "",
        "- [By status](#by-status)",
        "- [By number](#by-number)",
        "",
        "## By status",
    ]
    groups: dict[str, list[Epic]] = {}
    for epic in work.epics:
        group = _status_group(epic)
        if group:
            groups.setdefault(group, []).append(epic)
    if not groups:
        lines += ["", "Every epic is Closed."]
    for name in ("Active", "New", "Deferred", "Removed"):
        if name in groups:
            lines += [
                "",
                f"### {name}",
                "",
                *_EPIC_HEADER,
                *(_epic_row(work, epic) for epic in groups[name]),
            ]
    ranges: dict[tuple[int, int], list[Epic]] = {}
    for epic in work.epics:
        ranges.setdefault(epic_range(epic.number), []).append(epic)
    lines += ["", "## By number"]
    for span in sorted(ranges):
        lines += [
            "",
            f"### {range_label(*span)}",
            "",
            *_EPIC_HEADER,
            *(_epic_row(work, epic) for epic in ranges[span]),
        ]
    return _body(lines)


def render_stories(feature: Feature) -> str:
    """The body of a feature page's stories region."""
    if not feature.stories:
        return "\nNo stories yet.\n\n"
    lines = [
        "",
        f"**Stories:** {_story_counts(feature)}",
        "",
        "| Story | State | Depends on |",
        "| -- | -- | -- |",
    ]
    for story in feature.stories:
        text = f"{story.id} \u2014 {story.title}"
        lines.append(
            f"| [{_cell(text)}](#{MarkdownUtils.slugify(text)}) "
            f"| {story.state or _NO_FEATURES} | {story.depends_on or _NO_FEATURES} |"
        )
    return _body(lines)


def render_features(work: Work, epic: Epic) -> str:
    """The body of *epic*'s features region: one row per feature file."""
    lines = [
        "",
        "| Feature | State | Iteration | Stories |",
        "| -- | -- | -- | -- |",
    ]
    for feature in work.features:
        if feature.epic_dir != epic.dir:
            continue
        deferred = "deferred" in tag_set(feature.page.get("Tags"))
        iteration = feature.iteration or ("deferred" if deferred else _NO_FEATURES)
        title = _cell(feature.page.title)
        lines.append(
            f"| [{title}]({feature.page.path.name}) | {feature.page.get('State') or ''} "
            f"| {iteration} | {_story_counts(feature)} |"
        )
    return _body(lines)
