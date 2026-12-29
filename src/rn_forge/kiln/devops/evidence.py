"""The security evidence record of a release run, read through the GitHub API."""

from __future__ import annotations

import copy
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

from rn_forge.kiln.devops import github, package_json, umbrella

_REPO = "repos/{owner}/{repo}"
_SOURCES = frozenset(
    {
        "lint-job",
        "job",
        "not-checked",
        "release-asset",
        "attestation",
        "file",
        "scorecard-run",
    }
)
_FAILED = frozenset({"failure", "cancelled", "timed_out"})


def load_controls(path: Path) -> dict[str, Any]:
    """Return the parsed controls file at `path`.

    Raises:
        ValueError: When the file is missing, is not JSON, or names an unknown source.
    """
    try:
        body: dict[str, Any] = package_json.read_json(path)
        sources = {control["source"] for control in body["controls"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError(f"cannot read controls file {path}: {error}") from error
    unknown = sources - _SOURCES
    if unknown:
        raise ValueError(f"unknown control source '{min(unknown)}'")
    return body


def _read(path: str) -> Any:
    status, body = github.api(path)
    if status != 200:
        raise ValueError(f"GitHub API {path}: HTTP {status}")
    return body


def _tags(sha: str) -> list[str]:
    tags: list[str] = []
    for ref in _read(f"{_REPO}/git/matching-refs/tags"):
        obj = ref["object"]
        if obj["type"] == "tag":
            obj = _read(f"{_REPO}/git/tags/{obj['sha']}")["object"]
        if obj["sha"] == sha:
            tags.append(ref["ref"].removeprefix("refs/tags/"))
    return sorted(tags)


def _package(tag: str, repository: str) -> dict[str, str]:
    name, _, version = tag.rpartition("-v")
    if not name:
        name, version = repository.partition("/")[2], tag[1:]
    return {"name": name, "version": version, "tag": tag}


def _release(tag: str) -> dict[str, Any] | None:
    body: dict[str, Any] | None = github.api(f"{_REPO}/releases/tags/{tag}")[1]
    return body


def _entry(result: str, url: str | None, detail: str) -> tuple[str, dict[str, Any]]:
    return result, {"url": url, "detail": detail}


def _find(jobs: list[dict[str, Any]], wanted: str) -> dict[str, Any] | None:
    return next(
        (
            j
            for j in jobs
            if j["name"] == wanted or j["name"].startswith(f"{wanted} / ")
        ),
        None,
    )


def _outcome(job: dict[str, Any] | None) -> str:
    conclusion = job["conclusion"] if job else None
    if conclusion == "success":
        return "passed"
    return "failed" if conclusion in _FAILED else "not run"


def _job(
    control: dict[str, Any], jobs: list[dict[str, Any]]
) -> tuple[str, dict[str, Any]]:
    wanted: list[str] = control.get("jobs") or [control["job"]]
    ran = [(name, _find(jobs, name)) for name in wanted]
    # A failure outranks a success; with neither, no job decided the result.
    name, found = next(
        (
            entry
            for outcome in ("failed", "passed")
            for entry in ran
            if _outcome(entry[1]) == outcome
        ),
        (" or ".join(wanted), ran[0][1] if len(ran) == 1 else None),
    )
    detail = f"job {name}"
    if control["source"] == "lint-job":
        detail += f", step {control['step']}"
    return _entry(_outcome(found), found["html_url"] if found else None, detail)


def _sbom(
    releases: list[tuple[str, dict[str, Any] | None]],
) -> tuple[str, dict[str, Any]]:
    if not releases:
        return _entry("not run", None, "no package tagged at the commit")
    details: list[str] = []
    passed = True
    for tag, release in releases:
        if release is None:
            details.append(f"{tag}: no release")
            passed = False
            continue
        sboms = [
            a["name"] for a in release["assets"] if a["name"].endswith(".cdx.json")
        ]
        passed = passed and bool(sboms)
        details.append(f"{tag}: {', '.join(sboms)}" if sboms else f"{tag}: no SBOM")
    first = next((r["html_url"] for _, r in releases if r), None)
    return _entry("passed" if passed else "failed", first, "; ".join(details))


def _attestation(
    packages: list[dict[str, str]],
    releases: list[tuple[str, dict[str, Any] | None]],
    mode: str,
) -> tuple[str, dict[str, Any]]:
    if not packages:
        return _entry("not run", None, "no package tagged at the commit")
    files: list[tuple[str, int]] = []
    for _, release in releases:
        for asset in (release or {"assets": []})["assets"]:
            if asset["name"].endswith(".publish.attestation"):
                continue
            digest = asset.get("digest")
            status = github.api(f"{_REPO}/attestations/{digest}")[0] if digest else 0
            files.append((asset["name"], status))
    if mode == "pypi":
        for package in packages:
            name, version = package["name"], package["version"]
            for filename in sorted(github.indexed_files("pypi.org", name, version)):
                if filename.endswith(".whl"):
                    files.append(
                        (
                            filename,
                            github.pypi_provenance_status(name, version, filename),
                        )
                    )
    result = "passed" if all(status == 200 for _, status in files) else "failed"
    return _entry(result, None, "; ".join(f"{name} {status}" for name, status in files))


def _scorecard(full_name: str, branch: str) -> tuple[str, dict[str, Any]]:
    status, body = github.api(
        f"{_REPO}/actions/workflows/scorecard.yml/runs"
        f"?branch={branch}&status=completed&per_page=1"
    )
    runs: list[dict[str, Any]] = body["workflow_runs"] if status == 200 else []
    if not runs:
        return _entry("not run", None, "no completed run")
    run = runs[0]
    detail = f"commit {run['head_sha']}"
    scored = github.scorecard_result(full_name)
    if scored is not None:
        detail += (
            f", score {scored['score']}, Scorecard {scored['scorecard']['version']}"
        )
    result = "passed" if run["conclusion"] == "success" else "failed"
    return _entry(result, run["html_url"], detail)


def collect(
    controls: dict[str, Any], run: int, attempt: int, sha: str
) -> dict[str, Any]:
    """Return the evidence record of run `run`, attempt `attempt`, for the commit `sha`.

    Args:
        controls: The result of `load_controls`.
        run: The workflow run ID.
        attempt: The run attempt number.
        sha: The pushed commit.

    Raises:
        ValueError: When the repository, the jobs or the tags cannot be read.
    """
    repository = _read(_REPO)
    full_name: str = repository["full_name"]
    jobs = _read(f"{_REPO}/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100")[
        "jobs"
    ]
    packages = [_package(tag, full_name) for tag in _tags(sha)]
    releases = [(p["tag"], _release(p["tag"])) for p in packages]
    entries: list[dict[str, Any]] = []
    for control in controls["controls"]:
        source = control["source"]
        if not control["runs"]:
            result, evidence = _entry("not run", None, "not run by this repository")
        elif source in ("lint-job", "job"):
            result, evidence = _job(control, jobs)
        elif source == "not-checked":
            result, evidence = _entry("not checked", None, "not read by CI")
        elif source == "release-asset":
            result, evidence = _sbom(releases)
        elif source == "attestation":
            result, evidence = _attestation(packages, releases, controls["release"])
        elif source == "file":
            found = github.api(f"{_REPO}/contents/SECURITY.md?ref={sha}")[0]
            result = "passed" if found == 200 else "failed"
            evidence = {
                "url": f"https://github.com/{full_name}/blob/{sha}/SECURITY.md",
                "detail": "SECURITY.md",
            }
        else:
            result, evidence = _scorecard(full_name, repository["default_branch"])
        entries.append(
            {
                "name": control["name"],
                "effect": control["effect"],
                "result": result,
                "evidence": evidence,
            }
        )
    return {
        "repository": full_name,
        "commit": sha,
        "run": run,
        "attempt": attempt,
        "packages": packages,
        "controls": entries,
    }


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def table(record: dict[str, Any]) -> str:
    """Return the record's controls as a Markdown table, one row per control."""
    rows = ["| Control | Effect | Result | Evidence |", "| -- | -- | -- | -- |"]
    for control in record["controls"]:
        evidence = control["evidence"]
        shown = (
            f"[{_cell(evidence['detail'])}]({evidence['url']})"
            if evidence["url"]
            else _cell(evidence["detail"])
        )
        cells = [
            _cell(control["name"]),
            _cell(control["effect"]),
            control["result"],
            shown,
        ]
        rows.append(f"| {' | '.join(cells)} |")
    return "\n".join(rows)


_PUSH_PROTECTION = ("security_and_analysis", "secret_scanning_push_protection")
_FILLED = {"enabled": "passed", "disabled": "failed"}
_PAGE = """# Release {release} — security evidence

|  |  |
| -- | -- |
| **Release** | [Release {release}](index.md) |
| **Repository** | {repository} |
| **Commit** | `{commit}` |
| **Run** | [{run}, attempt {attempt}](https://github.com/{repository}/actions/runs/{run}/attempts/{attempt}) |

Rendered by `task release:evidence` from the run's `security-evidence` record.
Do not edit it by hand.

Passing this baseline is not a claim that the release is secure.

{table}
"""


def _fill(record: dict[str, Any], today: date) -> dict[str, Any]:
    filled = copy.deepcopy(record)
    pending = [c for c in filled["controls"] if c["result"] == "not checked"]
    if not pending:
        return filled
    status, body = github.api(_REPO)
    try:
        value = body[_PUSH_PROTECTION[0]][_PUSH_PROTECTION[1]]["status"]
    except KeyError, TypeError:
        return filled
    if status != 200 or value not in _FILLED:
        return filled
    detail = (
        f"GET repos/{record['repository']} security_and_analysis, {today.isoformat()}"
    )
    for control in pending:
        control["result"] = _FILLED[value]
        control["evidence"] = {"url": None, "detail": detail}
    return filled


def render_page(
    run: int, release: int, releases: Path, today: date | None = None
) -> Path:
    """Write the evidence page of `release` from run `run`'s record; return its path.

    Raises:
        ValueError: When the release's `index.md`, in `releases/R<a>-R<b>/release-<release>/`
            (`releases/release-0/` for release 0), does not exist, or
            the run has no `security-evidence` artifact.
    """
    folder = umbrella.release_folder(releases, release)
    if not (folder / "index.md").is_file():
        raise ValueError(f"no release page {folder / 'index.md'}")
    with tempfile.TemporaryDirectory() as scratch:
        found = github.download_artifact(run, "security-evidence", Path(scratch))
        source = Path(scratch) / "security-evidence.json"
        if not found or not source.is_file():
            raise ValueError(f"run {run} has no security-evidence artifact")
        record = package_json.read_json(source)
    filled = _fill(record, today or date.today())
    page = folder / "security.md"
    page.write_text(
        _PAGE.format(
            release=release,
            table=table(filled),
            **{k: record[k] for k in ("repository", "commit", "run", "attempt")},
        ),
        encoding="utf-8",
    )
    return page
