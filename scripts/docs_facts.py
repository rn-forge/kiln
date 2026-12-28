"""List the facts a rewritten page no longer holds.

Usage: docs_facts.py [--repo <path>] <git ref> <page>...

Compares each page in the working tree with the same page at the ref, with pages
relative to the repository. It reports and never judges: exit 0 whenever the
comparison ran, 2 when it could not (an unknown ref, a missing page, a path
outside the repository).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_DERIVED = re.compile(
    r"^[ \t]*<!-- BEGIN derived\b([^\n]*?)-->.*?^[ \t]*<!-- END derived\1-->",
    re.MULTILINE | re.DOTALL,
)
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_CODE = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\1(?!`)", re.DOTALL)
# Kinds after `command` and `code`, in the order they are taken out of the text.
_PATTERNS = (
    (
        "link",
        re.compile(
            r"(?:\]\(\s*<?|^[ \t]*\[[^\]\n]+\]:[ \t]*<?)([^)\s>]+)", re.MULTILINE
        ),
    ),
    ("id", re.compile(r"\b(ADR-\d{4}|ARCH-\d{4}|S\d+\.\d+\.\d+|F\d+\.\d+|E\d+)\b")),
    ("date", re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")),
    ("number", re.compile(r"(\d+(?:[.,]\d+)*)")),
)
_WORK_PAGE = re.compile(
    r"^docs/specs/epics/[^/]+/[^/]+/[^/]+\.md$|(?:^|/)release-\d+/index\.md$"
)
_HEADING = re.compile(r"^(#{1,6}) ")
_STORY = re.compile(r"^#{2,6} (S\d+\.\d+\.\d+)\b")
_ITEM = re.compile(r"^(?:[-*+]|\d+[.)]) ")
_STATE = "**State:**"
_ACCEPTANCE = "**Acceptance:**"


class Unreadable(Exception):
    """The comparison cannot run."""


@dataclass
class Story:
    state: str
    acceptance: str


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _unfence(text: str) -> tuple[str, set[str]]:
    """The text without its fenced blocks, and the non-empty lines inside them."""
    kept: list[str] = []
    commands: set[str] = set()
    fence = ""
    for line in text.splitlines():
        found = _FENCE.match(line)
        if not fence and found:
            fence = found.group(1)
            kept.append("")
        elif not fence:
            kept.append(line)
        elif found and found.group(1).startswith(fence) and not found.group(2).strip():
            fence = ""
        elif line.strip():
            commands.add(line.strip())
    return "\n".join(kept), commands


def collect(text: str) -> dict[str, set[str]]:
    """The facts in *text*, by kind, each match counted once."""
    rest, commands = _unfence(text)
    facts = {"command": commands}
    facts["code"] = {_collapse(found.group(2)) for found in _CODE.finditer(rest)}
    rest = _CODE.sub(" ", rest)
    for kind, pattern in _PATTERNS:
        facts[kind] = set(pattern.findall(rest))
        rest = pattern.sub(" ", rest)
    return facts


def _metadata(lines: list[str]) -> dict[str, str]:
    """The rows of the first table with an empty header, above the first section."""
    rows: dict[str, str] = {}
    title = next((i for i, line in enumerate(lines) if line.startswith("# ")), -1)
    inside = False
    for line in lines[title + 1 :]:
        if _HEADING.match(line):
            break
        if not line.startswith("|"):
            if inside:
                break
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if not inside:
            inside = not any(cells)
        elif len(cells) > 1 and set(cells[0]) - set("-: "):
            rows[cells[0].strip("*")] = _collapse(cells[1])
    return rows


def _state(body: list[str]) -> str:
    for index, line in enumerate(body):
        if line.startswith(_STATE):
            paragraph = [line.removeprefix(_STATE)]
            for after in body[index + 1 :]:
                if not after.strip():
                    break
                paragraph.append(after)
            return _collapse(" ".join(paragraph))
    return "none"


def _acceptance(body: list[str]) -> str:
    """How many top-level list items follow `**Acceptance:**`."""
    start = next(
        (i for i, line in enumerate(body) if line.startswith(_ACCEPTANCE)), None
    )
    if start is None:
        return "none"
    count = 0
    blank = False
    for line in body[start + 1 :]:
        if _ITEM.match(line):
            count += 1
        elif blank and line.strip() and not line[0].isspace():
            break
        blank = not line.strip()
    return str(count)


def _stories(lines: list[str]) -> dict[str, Story]:
    bodies: dict[str, list[str]] = {}
    current: list[str] | None = None
    level = 0
    for line in lines:
        heading = _HEADING.match(line)
        story = _STORY.match(line)
        if story and heading:
            level = len(heading.group(1))
            current = bodies.setdefault(story.group(1), [])
        elif heading and len(heading.group(1)) <= level:
            current = None
        elif current is not None:
            current.append(line)
    return {
        name: Story(_state(body), _acceptance(body)) for name, body in bodies.items()
    }


def _changes(old: str, new: str) -> list[str]:
    """What differs in the metadata and the stories of a work page."""
    before, after = (_unfence(text)[0].splitlines() for text in (old, new))
    found: list[str] = []

    def differ(name: str, was: str, now: str) -> None:
        if was != now:
            found.append(f"{name}: {was} -> {now}")

    rows, new_rows = _metadata(before), _metadata(after)
    for key in rows.keys() | new_rows.keys():
        differ(key, rows.get(key, "none"), new_rows.get(key, "none"))
    stories, new_stories = _stories(before), _stories(after)
    for name in stories.keys() | new_stories.keys():
        story, now = stories.get(name), new_stories.get(name)
        if story and now:
            differ(f"{name} state", story.state, now.state)
            differ(f"{name} acceptance lines", story.acceptance, now.acceptance)
        else:
            differ(
                name, "present" if story else "none", "present" if now else "none"
            )
    return sorted(found)


def findings(page: str, old: str, new: str) -> list[str]:
    """One `<kind>: <value>` for each fact of *old* that *new* lacks or changes."""
    old, new = _DERIVED.sub("", old), _DERIVED.sub("", new)
    now = collect(new)
    found = [
        f"{kind}: {value}"
        for kind, values in collect(old).items()
        for value in sorted(values - now[kind])
    ]
    if _WORK_PAGE.search(page):
        found += [f"changed: {change}" for change in _changes(old, new)]
    return found


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _relative(repo: Path, page: str) -> str:
    path = (repo / page).resolve()
    if not path.is_relative_to(repo):
        raise Unreadable(f"{page} is outside the repository")
    if not path.is_file():
        raise Unreadable(f"{page} is not a page in the working tree")
    return path.relative_to(repo).as_posix()


def compare(repo: Path, ref: str, pages: list[str]) -> list[str]:
    """The report: each page's path, then its findings.

    Raises:
        Unreadable: The repository, the ref or a page cannot be read.
    """
    if not repo.is_dir():
        raise Unreadable(f"{repo} is not a directory")
    if _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode:
        raise Unreadable(f"unknown ref {ref} in {repo}")
    report: list[str] = []
    for page in [_relative(repo, page) for page in pages]:
        report.append(page)
        old = _git(repo, "show", f"{ref}:./{page}")
        if old.returncode:
            report.append("  new page")
            continue
        found = findings(page, old.stdout, (repo / page).read_text(encoding="utf-8"))
        report += [f"  {line}" for line in found] or ["  nothing dropped"]
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("ref")
    parser.add_argument("pages", nargs="+", metavar="page")
    args = parser.parse_args(argv)
    try:
        report = compare(args.repo.resolve(), args.ref, args.pages)
    except Unreadable as error:
        print(f"docs facts: {error}", file=sys.stderr)
        return 2
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
