"""The GitHub Actions adapter: `$GITHUB_OUTPUT` lines and the event context."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from rn_forge.kiln.devops import package_json, proc


def output_lines(outputs: Mapping[str, object]) -> list[str]:
    """Return `key=value` lines for `$GITHUB_OUTPUT`, with non-strings as JSON."""
    return [
        f"{key}={value if isinstance(value, str) else json.dumps(value)}"
        for key, value in outputs.items()
    ]


def sonar_branch(event: str, ref_type: str, ref_name: str) -> str:
    """Return the Sonar branch name to analyze, or "" to leave a pull request to the scanner.

    Raises:
        ValueError: For a tag ref, or any event other than push,
            workflow_dispatch and pull_request.
    """
    if event == "pull_request":
        return ""
    if event not in ("push", "workflow_dispatch"):
        raise ValueError(f"unsupported event for Sonar analysis: {event}")
    if ref_type != "branch":
        raise ValueError(
            f"unsupported ref for Sonar analysis: {ref_type} {ref_name}; run it on a branch"
        )
    return ref_name


def sonar_target() -> str:
    """Return the `branch-arg=` output line for the run in `EVENT_NAME`, `REF_TYPE` and `REF_NAME`.

    Raises:
        ValueError: As `sonar_branch`.
    """
    branch = sonar_branch(
        os.environ["EVENT_NAME"], os.environ["REF_TYPE"], os.environ["REF_NAME"]
    )
    return f"branch-arg=-Dsonar.branch.name={branch}" if branch else "branch-arg="


def api(path: str) -> tuple[int, Any]:
    """Return the HTTP status and JSON body of `gh api <path>`; the body is None unless 200."""
    result = proc.run(["gh", "api", path], capture=True)
    if result.returncode == 0:
        return 200, package_json.parse_json(result.stdout)
    found = re.search(r"HTTP (\d{3})", result.stderr)
    return (int(found.group(1)) if found else 0), None


def download_artifact(run: int, name: str, dest: Path) -> bool:
    """Download artifact `name` of run `run` into `dest` with `gh run download`; return whether it succeeded."""
    command = ["gh", "run", "download", str(run), "-n", name, "-D", str(dest)]
    return proc.run(command, capture=True).returncode == 0


def run(command: list[str]) -> None:
    """Run `command` with its stdout sent to stderr.

    Raises:
        SystemExit: With the command's exit status when it fails.
    """
    result = proc.run(command, stdout=sys.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)


class ReleaseStatus(Enum):
    """Where a release stands: absent, a draft, or published."""

    NONE = "none"
    DRAFT = "draft"
    PUBLISHED = "published"


def release_status(tag: str) -> ReleaseStatus:
    """Return the status of the release `tag`.

    The release, not the tag, is the record of what shipped. Checking the tag
    instead would make a half-finished publish permanent: the tag would exist,
    the release would not, and every rerun would skip.
    """
    result = proc.run(
        ["gh", "release", "view", tag, "--json", "isDraft", "--jq", ".isDraft"],
        capture=True,
    )
    draft = result.stdout.strip() if result.returncode == 0 else ""
    return {"true": ReleaseStatus.DRAFT, "false": ReleaseStatus.PUBLISHED}.get(
        draft, ReleaseStatus.NONE
    )


def release_exists(tag: str) -> bool:
    """Return whether `gh release view` finds a release (draft or not) for `tag`."""
    return proc.run(["gh", "release", "view", tag], capture=True).returncode == 0


def remote_tag_exists(tag: str) -> bool:
    """Return whether `origin` has the tag `tag`.

    A tag without a published release is a release that failed after tagging;
    it must rebuild from the tag, because rebuilding from `HEAD` would ship a
    different commit under that version.

    Raises:
        SystemExit: With the exit status of a failing `git ls-remote`.
    """
    result = proc.run(
        ["git", "ls-remote", "--tags", "origin", f"refs/tags/{tag}"], capture=True
    )
    if result.returncode:
        raise SystemExit(result.returncode)
    return bool(result.stdout.strip())


def release_state(tag: str, status: ReleaseStatus, tagged: bool) -> dict[str, str]:
    """Return the `release-state` outputs: `tag`, `should-release`, `draft` and `tagged`.

    Args:
        tag: The release tag.
        status: The result of `release_status(tag)`.
        tagged: The result of `remote_tag_exists(tag)`.
    """
    return {
        "tag": tag,
        "should-release": _flag(status is not ReleaseStatus.PUBLISHED),
        "draft": _flag(status is ReleaseStatus.DRAFT),
        "tagged": _flag(tagged),
    }


def publish_commands(
    tag: str,
    title: str,
    target: str,
    files: Sequence[str],
    status: ReleaseStatus,
    tagged: bool,
    notes: str | None = None,
) -> list[list[str]]:
    """Return the `gh` commands that publish `tag`, or `[]` when it is already published.

    A leftover draft is deleted first. `gh release create` makes the tag itself
    at `target`, as part of publishing; tagging in a separate earlier step is
    what made a failed upload unrecoverable. On a resumed release the tag
    already exists and is reused as it is, with `--verify-tag`.

    Args:
        tag: The release tag.
        title: The release title.
        target: The commit a new tag is made at.
        files: The assets to upload, in order.
        status: The result of `release_status(tag)`.
        tagged: The result of `remote_tag_exists(tag)`.
        notes: A file holding the release notes. The release is then not marked
            "Latest"; without it, GitHub generates the notes.
    """
    if status is ReleaseStatus.PUBLISHED:
        return []
    commands: list[list[str]] = []
    if status is ReleaseStatus.DRAFT:
        commands.append(["gh", "release", "delete", tag, "--yes"])
    where = ["--verify-tag"] if tagged else ["--target", target]
    text = (
        ["--generate-notes"]
        if notes is None
        else ["--notes-file", notes, "--latest=false"]
    )
    commands.append(
        ["gh", "release", "create", tag, *files, *where] + ["--title", title, *text]
    )
    return commands


def upload_commands(
    index: Literal["pypi", "testpypi"],
    name: str,
    version: str,
    files: Sequence[str],
    indexed: frozenset[str],
) -> list[list[str]]:
    """Return the `uv publish` command that uploads the files `index` lacks, or `[]` when it has them all.

    Only wheels, sdists and their `.publish.attestation` files are uploaded; any other file is ignored.
    A file whose basename is in `indexed`, and the attestation of such a file, is dropped.

    Args:
        index: The index to upload to.
        name: The package name.
        version: The package version.
        files: The built files, in order.
        indexed: The result of `indexed_files` for `name` and `version`.
    """
    suffix = ".publish.attestation"
    kept = [
        f
        for f in files
        if f.endswith((".whl", ".tar.gz", suffix))
        and os.path.basename(f).removesuffix(suffix) not in indexed
    ]
    if not any(f.endswith((".whl", ".tar.gz")) for f in kept):
        return []
    command = ["uv", "publish", "--trusted-publishing", "always"]
    if index == "testpypi":
        command += ["--publish-url", "https://test.pypi.org/legacy/"]
    return [command + kept]


def indexed_files(host: str, name: str, version: str) -> frozenset[str]:
    """Return the filenames the index at `host` (`pypi.org` or `test.pypi.org`) holds for `name` at `version`.

    Raises:
        urllib.error.URLError: For any answer other than 200 and 404.
    """
    url = f"https://{host}/pypi/{name}/{version}/json"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            body = package_json.parse_json(response.read())
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return frozenset()
        raise
    return frozenset(entry["filename"] for entry in body["urls"])


def pypi_provenance_status(name: str, version: str, filename: str) -> int:
    """Return the HTTP status of PyPI's integrity API for `filename` of `name` at `version`."""
    url = f"https://pypi.org/integrity/{name}/{version}/{filename}/provenance"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        return error.code


def scorecard_result(repository: str) -> dict[str, Any] | None:
    """Return the Scorecard API's newest result for `repository`, or None for any answer other than 200."""
    url = f"https://api.securityscorecards.dev/projects/github.com/{repository}"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            body: dict[str, Any] = package_json.parse_json(response.read())
    except urllib.error.URLError, ValueError:
        return None
    return body


def already_published(tag: str) -> None:
    """Write the message for a release that is already published to stderr."""
    print(f"Release {tag} already published; nothing to do.", file=sys.stderr)


def release_source(tag: str) -> str:
    """Check out `tag` when `origin` has it, and return the checked-out commit.

    Raises:
        SystemExit: With the exit status of a failing `git` command.
    """
    if remote_tag_exists(tag):
        run(["git", "fetch", "--no-tags", "origin", f"refs/tags/{tag}:refs/tags/{tag}"])
        run(["git", "checkout", "--detach", tag])
    result = proc.run(["git", "rev-parse", "HEAD"], capture=True)
    if result.returncode:
        raise SystemExit(result.returncode)
    return result.stdout.strip()


def _flag(value: bool) -> str:
    return "true" if value else "false"
