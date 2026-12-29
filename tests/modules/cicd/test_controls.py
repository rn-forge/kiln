"""The security control catalog."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from rn_forge.kiln.composition import cycle
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.cicd import controls, registry
from tests.modules.cicd.support import _ci_jobs, _rendered
from tests.modules.cicd.test_evidence_job import CONTROLS_PATH, _evidence_root
from tests.modules.tasks.graph import TASK_CALL, load_graph, reachable_from

ALL = (
    ArchetypeName.PYTHON_LIB,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
    ArchetypeName.NODE_LIB,
)


def _cell(archetype: str, name: str) -> str:
    for line in controls.render_catalog(archetype).splitlines()[2:]:
        cell = line.strip("|").split(" | ")[0].strip()
        if cell == name or cell.startswith(f"{name} ("):
            return cell
    raise AssertionError(name)


def test_every_security_check_has_a_control() -> None:
    for c in registry.CHECKS:
        if c.security:
            assert any(c.name in k.checks for k in controls.CONTROLS), c.name


def test_control_checks_are_security_checks() -> None:
    security = {c.name for c in registry.CHECKS if c.security}
    for control in controls.CONTROLS:
        assert set(control.checks) <= security, control.name


def test_control_names_are_unique() -> None:
    names = [c.name for c in controls.CONTROLS]
    assert len(names) == len(set(names))


def test_catalog_lists_every_control_in_order() -> None:
    lines = controls.render_catalog(ArchetypeName.NODE_LIB).splitlines()
    assert lines[0] == "| Control | Effect | Result from | Evidence |"
    assert len(lines) == 2 + len(controls.CONTROLS)
    for line, control in zip(lines[2:], controls.CONTROLS, strict=True):
        assert line.startswith(f"| {control.name}")
        assert line.count("|") == 5


def test_catalog_names_only_the_archetypes_checks() -> None:
    audit = "Dependency audit"
    assert (
        _cell(ArchetypeName.PYTHON_WEB_APP, audit)
        == "Dependency audit (`pip-audit`, `pnpm-audit`)"
    )
    assert _cell(ArchetypeName.NODE_LIB, audit) == "Dependency audit (`pnpm-audit`)"
    assert "pip-audit" not in controls.render_catalog(ArchetypeName.NODE_LIB)
    assert (
        _cell(ArchetypeName.PYTHON_TOOL, "Source scan")
        == "Source scan (ruff check and format)"
    )
    for archetype in ALL:
        assert _cell(archetype, "Push protection") == "Push protection"


PYTHON = tuple(a for a in ALL if a != ArchetypeName.NODE_LIB)


@pytest.mark.parametrize("archetype", PYTHON)
def test_a_python_controls_file_is_unchanged(tmp_path: Path, archetype: str) -> None:
    root = _evidence_root(tmp_path, archetype, True)
    rows = json.loads(_rendered(root)[CONTROLS_PATH])["controls"]
    scan = next(r for r in rows if r["name"] == "Source scan")
    assert (scan["source"], scan["job"], scan["step"]) == (
        "lint-job",
        "validate",
        "Validate",
    )
    assert not any("jobs" in r for r in rows)


def _job_runs(root: Path, job: str) -> tuple[set[str], set[str]]:
    """The tasks the steps of the `ci.yml` job reach, and the Nx targets they pass."""
    graph, namespaces = load_graph(root)
    tasks: set[str] = set()
    targets: set[str] = set()
    for step in _ci_jobs(root)[job]["steps"]:  # type: ignore[union-attr]
        run = str(step.get("run", ""))  # type: ignore[union-attr]
        for name in TASK_CALL.findall(run):
            tasks |= reachable_from(name, graph, namespaces)
        passed = re.search(r"task ci:test -- (.+)", run)
        if passed:
            targets |= set(passed.group(1).split())
    return tasks, targets


def _checks_of(cell: str, table: dict[str, object]) -> list[str]:
    """The check names in the parentheses of a catalog cell. A name may hold commas."""
    rest = cell.partition(" (")[2].removesuffix(")").replace("`", "")
    found: list[str] = []
    while rest:
        name = next(
            (k for k in sorted(table, key=len, reverse=True) if rest.startswith(k)),
            None,
        )
        assert name, f"no entry for the check in {rest!r}"
        found.append(name)
        rest = rest.removeprefix(name)
        assert not rest or rest.startswith(", "), rest
        rest = rest.removeprefix(", ")
    return found


@pytest.mark.parametrize("archetype", ALL)
def test_each_control_names_a_job_that_runs_its_checks(
    tmp_path: Path, archetype: str
) -> None:
    root = _evidence_root(tmp_path, archetype, True)
    cycle.apply(root)
    licenses = ["python:lint:licenses"]
    if archetype == ArchetypeName.PYTHON_WEB_APP:
        licenses.append("node:lint:licenses")
    elif archetype == ArchetypeName.NODE_LIB:
        licenses = ["node:lint:licenses"]
    # Each check's tasks, or the Nx targets that `task ci:test` must be passed.
    table: dict[str, object] = {
        "pip-audit": ["python:lint:audit"],
        "pnpm-audit": ["node:lint:audit"],
        "licenses": licenses,
        "ruff check and format": ["python:lint"],
        "secret-scan": ["ci:secret-scan"],
        "Nx lint and typecheck": ["node:lint", "node:typecheck"],
        "Nx lint, test, build": {"lint", "test", "build"},
    }
    rows = json.loads(
        (root / CONTROLS_PATH).read_text(encoding="utf-8"),
    )["controls"]
    checked = 0
    for row in rows:
        jobs = row.get("jobs", [row["job"]] if "job" in row else [])
        if not jobs:
            continue
        names = _checks_of(_cell(archetype, row["name"]), table)
        assert names, row["name"]
        for job in jobs:
            tasks, targets = _job_runs(root, job)
            for name in names:
                needed = table[name]
                have = targets if isinstance(needed, set) else tasks
                assert set(needed) <= have, (row["name"], job, name)  # type: ignore[arg-type]
                checked += 1
    assert checked


def test_the_catalog_names_the_job_of_each_result() -> None:
    catalog = controls.render_catalog(ArchetypeName.NODE_LIB).splitlines()
    scan = next(line for line in catalog if line.startswith("| Source scan"))
    assert "`test-cloud` or `test-local`" in scan
    audit = next(line for line in catalog if line.startswith("| Dependency audit"))
    assert "`validate`" in audit
    for archetype in (*ALL, ArchetypeName.DOCS_SITE):
        assert "runs `task lint`" not in controls.render_catalog(archetype)
