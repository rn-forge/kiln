"""The security control catalog a release's evidence record reports."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from rn_forge.kiln.archetypes import load
from rn_forge.kiln.constants import CONFIG_PATH
from rn_forge.kiln.modules.cicd import registry

__all__ = [
    "CONTROLS",
    "LINT_JOB",
    "LINT_STEP",
    "Effect",
    "SecurityControl",
    "Source",
    "manifest",
    "render_catalog",
]

LINT_JOB = "validate"
"""The `ci.yml` job that runs `task lint`."""

LINT_STEP = "Validate"
"""The name of the step in `LINT_JOB` that runs it."""


class Effect(StrEnum):
    """What a control does when it finds a problem."""

    FAILS = "fails the build"
    BLOCKS_PUSH = "blocks the push"
    REPORTS = "reports only"


class Source(StrEnum):
    """Where the evidence collector reads a control's result."""

    LINT_JOB = "lint-job"
    JOB = "job"
    NOT_CHECKED = "not-checked"
    RELEASE_ASSET = "release-asset"
    ATTESTATION = "attestation"
    FILE = "file"
    SCORECARD_RUN = "scorecard-run"


@dataclass(frozen=True)
class SecurityControl:
    """One security control: its effect, where its result comes from, its evidence."""

    name: str
    effect: Effect
    source: Source
    result_from: str
    evidence: str
    checks: tuple[str, ...] = ()


CONTROLS: tuple[SecurityControl, ...] = (
    SecurityControl(
        "Dependency audit",
        Effect.FAILS,
        Source.LINT_JOB,
        f"the `{LINT_JOB}` job's conclusion",
        "that job's URL and the step name",
        ("pip-audit", "pnpm-audit"),
    ),
    SecurityControl(
        "Licence inventory",
        Effect.FAILS,
        Source.LINT_JOB,
        f"the `{LINT_JOB}` job's conclusion",
        "that job's URL and the step name, with the deny list in force",
        ("licenses",),
    ),
    SecurityControl(
        "Source scan",
        Effect.FAILS,
        Source.LINT_JOB,
        f"the `{LINT_JOB}` job's conclusion",
        "that job's URL and the step name",
        ("ruff check and format", "Nx lint, test, build"),
    ),
    SecurityControl(
        "Secret scan",
        Effect.FAILS,
        Source.JOB,
        "the `secret-scan` job's conclusion",
        "the job's URL",
        ("secret-scan",),
    ),
    SecurityControl(
        "Push protection",
        Effect.BLOCKS_PUSH,
        Source.NOT_CHECKED,
        "not read by CI: recorded `not checked` and filled when the page is rendered",
        "the API call and its date",
    ),
    SecurityControl(
        "SBOM",
        Effect.REPORTS,
        Source.RELEASE_ASSET,
        "a `*.cdx.json` asset on each package's GitHub release",
        "the release URL and the asset names",
    ),
    SecurityControl(
        "Attestation",
        Effect.REPORTS,
        Source.ATTESTATION,
        "`gh attestation verify` on each released artifact, or the PyPI "
        'integrity API for each wheel when `[ci] release = "pypi"`',
        "the HTTP status per file",
    ),
    SecurityControl(
        "`SECURITY.md`",
        Effect.REPORTS,
        Source.FILE,
        "the file exists at the repository root at the pushed commit",
        "its path",
    ),
    SecurityControl(
        "Scorecard",
        Effect.REPORTS,
        Source.SCORECARD_RUN,
        "the newest `scorecard.yml` run on the default branch",
        "its run URL, score, version and the commit it scored",
        ("scorecard",),
    ),
)
"""Every security control, in the order the catalog lists them."""

_ROW_JOBS: Mapping[tuple[str, str], tuple[str, ...]] = {
    ("Source scan", "node"): ("test-cloud", "test-local"),
}
"""The `ci.yml` jobs a control's result comes from in one layout, where that is not
the job its source names. One of them runs."""


_CHECK_NAMES: Mapping[tuple[str, str], str] = {
    ("Nx lint, test, build", "web"): "Nx lint and typecheck",
    ("Nx lint, test, build", "node"): "Nx lint",
}
"""How a control names a check in one layout: only the part that scans source."""


def _check_name(name: str, archetype: str) -> str:
    return _CHECK_NAMES.get((name, load(archetype).layout), registry.name_cell(name))


def _jobs(control: SecurityControl, archetype: str) -> tuple[str, ...]:
    return _ROW_JOBS.get((control.name, load(archetype).layout), ())


def _result_cells(control: SecurityControl, archetype: str) -> list[str]:
    jobs = _jobs(control, archetype)
    if not jobs:
        return [control.result_from, control.evidence]
    named = " or ".join(f"`{job}`" for job in jobs)
    return [
        f"the conclusion of {named}, whichever ran",
        "that job's URL and name",
    ]


def _control_cell(control: SecurityControl, archetype: str) -> str:
    by_name = {c.name: c for c in registry.CHECKS}
    run = [
        _check_name(name, archetype)
        for name in control.checks
        if archetype in by_name[name].archetypes
    ]
    return f"{control.name} ({', '.join(run)})" if run else control.name


def render_catalog(archetype: str) -> str:
    """The control catalog as a Markdown table, naming the checks *archetype* runs."""
    rows = [
        [
            _control_cell(c, archetype),
            c.effect.value,
            *_result_cells(c, archetype),
        ]
        for c in CONTROLS
    ]
    return registry.table(["Control", "Effect", "Result from", "Evidence"], rows)


def manifest(
    enabled: frozenset[str], release: str, archetype: str
) -> dict[str, object]:
    """The controls file `kiln-devops evidence collect` reads, for a repository running *enabled* checks."""
    by_name = {c.name: c for c in registry.CHECKS}
    rows: list[dict[str, object]] = []
    for control in CONTROLS:
        row: dict[str, object] = {
            "name": control.name,
            "effect": control.effect.value,
            "source": control.source.value,
            "runs": not control.checks or any(n in enabled for n in control.checks),
        }
        jobs = _jobs(control, archetype)
        if jobs:
            row["source"] = Source.JOB.value
            row["jobs"] = list(jobs)
        elif control.source is Source.LINT_JOB:
            row["job"] = LINT_JOB
            row["step"] = LINT_STEP
        elif control.source is Source.JOB:
            row["job"] = by_name[control.checks[0]].job
        rows.append(row)
    return {
        "generated": (
            f"Generated by kiln from {CONFIG_PATH.as_posix()}"
            " — do not edit; run 'kiln apply'"
        ),
        "release": release,
        "controls": rows,
    }
