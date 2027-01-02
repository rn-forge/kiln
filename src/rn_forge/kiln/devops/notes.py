"""Release notes: a section of a Keep a Changelog or `nx release` file."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path


def _version_heading(version: str) -> re.Pattern[str]:
    return re.compile(
        rf"^## (?:\[{re.escape(version)}\](?: - .*)?|{re.escape(version)}(?: \(.*\))?)"
        r"[ \t]*$",
        re.MULTILINE,
    )


def changelog_section(changelog: str, version: str) -> str:
    """Return the body under the version's heading up to the next `## ` heading.

    The heading is `## [<version>]` (Keep a Changelog) or `## <version>`
    (`nx release`), followed by the end of the line or ` - <date>` / ` (<date>)`
    respectively; the version must match exactly.

    Args:
        changelog: The text of a Keep a Changelog file.
        version: The version whose section to return.

    Returns:
        The section body with surrounding whitespace removed.

    Raises:
        ValueError: The version has no heading, or its body is empty.
    """
    heading = _version_heading(version)
    match = heading.search(changelog)
    if match is None:
        raise ValueError(f"no heading for version {version} in the changelog")
    rest = changelog[match.end() :]
    following = re.search(r"^## ", rest, re.MULTILINE)
    body = (rest[: following.start()] if following else rest).strip()
    if not body:
        raise ValueError(f"the section for version {version} is empty")
    return body


def stamp_unreleased(changelog: str, version: str, today: str) -> str:
    """Move the `## [Unreleased]` body under a new heading for the version.

    The new `## [<version>] - <today>` section sits directly below an empty
    `## [Unreleased]` heading; every other line is unchanged.

    Args:
        changelog: The text of a Keep a Changelog file.
        version: The version to stamp.
        today: The date for the heading, as `YYYY-MM-DD`.

    Returns:
        The changelog with the unreleased body under the version's heading.

    Raises:
        ValueError: There is no `[Unreleased]` heading, its body is empty, or
            the version already has a heading.
    """
    unreleased = re.search(r"^## \[Unreleased\][ \t]*$", changelog, re.MULTILINE)
    if unreleased is None:
        raise ValueError("no [Unreleased] heading in the changelog")
    rest = changelog[unreleased.end() :]
    following = re.search(r"^## ", rest, re.MULTILINE)
    body = (rest[: following.start()] if following else rest).strip()
    if not body:
        raise ValueError("the [Unreleased] section is empty")
    if _version_heading(version).search(changelog):
        raise ValueError(f"the changelog already has a heading for version {version}")
    tail = f"\n\n{rest[following.start() :]}" if following else "\n"
    return (
        f"{changelog[: unreleased.start()]}## [Unreleased]\n\n"
        f"## [{version}] - {today}\n\n{body}{tail}"
    )


def unreleased_check(path: Path) -> None:
    """Fail unless the changelog at `path` has a non-empty `[Unreleased]` section.

    Raises:
        OSError: The file cannot be read.
        ValueError: The section is missing or empty.
    """
    changelog_section(path.read_text(encoding="utf-8"), "Unreleased")


def stamp_changelog(path: Path, version: str) -> None:
    """Stamp the changelog at `path` with `version`, dated today (UTC).

    Raises:
        OSError: The file cannot be read or written.
        ValueError: As `stamp_unreleased`.
    """
    stamped = stamp_unreleased(
        path.read_text(encoding="utf-8"),
        version,
        datetime.now(UTC).date().isoformat(),
    )
    path.write_text(stamped, encoding="utf-8")
