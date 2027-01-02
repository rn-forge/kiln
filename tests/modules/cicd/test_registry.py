"""The check registry."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from rn_forge.kiln import archetypes
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.cicd import registry
from rn_forge.kiln.modules.cicd.config import CiConfig
from rn_forge.kiln.modules.cicd.registry import Switch
from tests.conftest import LIB_PACKAGES
from tests.modules.cicd.support import (
    _ci_jobs,
    _ci_tasks_text_of,
    _root,
    _sonar_root,
)
from tests.modules.tasks.graph import TASK_CALL, load_graph, reachable_from

COLUMNS = (
    "lib",
    "tool",
    "app",
    "web-api",
    "web-app",
    ArchetypeName.NODE_LIB,
    ArchetypeName.DOCS_SITE,
)
ALL = archetypes.shipped()


def _check(name: str) -> registry.CiCheck:
    return next(c for c in registry.CHECKS if c.name == name)


def _ci(checks: dict[str, Any]) -> CiConfig:
    return CiConfig(checks=checks)


def test_names_are_unique() -> None:
    names = [c.name for c in registry.CHECKS]
    assert len(names) == len(set(names))


def test_switch_and_default() -> None:
    for name in ("licenses", "secret-scan"):
        assert (_check(name).switch, _check(name).default) == (Switch.CONFIGURED, True)
    for name in ("umbrella-release", "release-evidence", "scorecard"):
        assert (_check(name).switch, _check(name).default) == (Switch.CONFIGURED, False)
    assert _check("internal-ranges").switch is Switch.DERIVED
    special = {
        "licenses",
        "secret-scan",
        "umbrella-release",
        "release-evidence",
        "scorecard",
        "internal-ranges",
    }
    for c in registry.CHECKS:
        if c.name not in special:
            assert c.switch is Switch.STANDARD


def test_configured_rows_have_keys() -> None:
    assert registry.configured_names() == {
        "licenses",
        "secret-scan",
        "umbrella-release",
        "release-evidence",
        "scorecard",
    }
    assert all(
        (c.name in registry.configured_names()) == (c.switch is Switch.CONFIGURED)
        for c in registry.CHECKS
    )


def test_check_enabled_by_archetype_and_switch() -> None:
    pip_audit = _check("pip-audit")
    assert registry.enabled(pip_audit, _ci({}), ArchetypeName.NODE_LIB, 1) is False
    assert registry.enabled(pip_audit, _ci({}), ArchetypeName.PYTHON_LIB, 1) is True

    licenses = _check("licenses")
    assert registry.enabled(licenses, _ci({}), ArchetypeName.PYTHON_LIB, 1) is True
    assert (
        registry.enabled(
            licenses, _ci({"licenses": False}), ArchetypeName.PYTHON_LIB, 1
        )
        is False
    )
    assert registry.enabled(
        licenses, _ci({"licenses": {"deny": []}}), ArchetypeName.PYTHON_LIB, 1
    )
    scorecard = _check("scorecard")
    assert registry.enabled(scorecard, _ci({}), ArchetypeName.PYTHON_APP, 1) is False
    assert (
        registry.enabled(
            scorecard, _ci({"scorecard": True}), ArchetypeName.PYTHON_APP, 1
        )
        is True
    )

    ranges = _check("internal-ranges")
    assert registry.enabled(ranges, _ci({}), ArchetypeName.PYTHON_LIB, 2) is True
    assert registry.enabled(ranges, _ci({}), ArchetypeName.PYTHON_LIB, 1) is False
    assert registry.enabled(ranges, _ci({}), ArchetypeName.NODE_LIB, 0) is True
    assert registry.enabled(ranges, _ci({}), ArchetypeName.PYTHON_APP, 5) is False


def test_matrix_rows_match_the_page() -> None:
    lines = registry.render_matrix(None).splitlines()
    assert lines[0] == (
        "| Check | Verb | lib | tool | app | web-api | web-app | node-lib "
        "| docs-site | Switch and key |"
    )
    assert len(lines) == 2 + len(registry.CHECKS)
    for line in lines[2:]:
        assert line.count("|") == 11


def test_matrix_for_one_archetype() -> None:
    table = registry.render_matrix(ArchetypeName.NODE_LIB)
    lines = table.splitlines()
    assert lines[0] == "| Check | Verb | Switch and key |"
    expected = [c for c in registry.CHECKS if ArchetypeName.NODE_LIB in c.archetypes]
    assert len(lines) == 2 + len(expected)
    assert "pip-audit" not in table
    assert "node:lint" not in table
    assert "| `licenses` | `task lint` |" in table
    assert "default `nx-dispatch`; the other choices are `npm` or `none`" in table
    assert "lib |" not in lines[0]
    assert registry.for_archetype(ArchetypeName.NODE_LIB) == expected
    assert all(a in ALL for c in registry.CHECKS for a in c.archetypes)


def test_a_web_apps_matrix_names_the_frontend_tests() -> None:
    table = registry.render_matrix(ArchetypeName.PYTHON_WEB_APP)
    assert (
        "| Nx lint, test, build | `task lint`, `task typecheck`, "
        "`task ci:test:frontend` | S |"
    ) in table
    assert "default `tag-exists`; the other choice is `none`" in table


def test_registry_row() -> None:
    row = _check("pnpm-audit")
    assert row.switch is Switch.STANDARD
    assert row.archetypes == frozenset(
        {ArchetypeName.PYTHON_WEB_APP, ArchetypeName.NODE_LIB}
    )
    assert row.verb == "`task node:lint:audit`"
    assert "pnpm-audit" not in registry.configured_names()
    assert registry.configured_names() == {
        "licenses",
        "secret-scan",
        "umbrella-release",
        "release-evidence",
        "scorecard",
    }


def test_the_registry() -> None:
    assert _check("pnpm-audit").archetypes == frozenset(
        {ArchetypeName.PYTHON_WEB_APP, ArchetypeName.NODE_LIB}
    )


def _verb_of_row(name: str) -> str:
    cell = registry.name_cell(name)
    for line in registry.render_matrix(None).splitlines()[2:]:
        cols = [p.strip() for p in line.strip("|").split(" | ")]
        if cols[0] == cell:
            return cols[1]
    raise AssertionError(name)


def test_node_only_row_uses_node() -> None:
    assert _verb_of_row("pnpm-audit") == "`task node:lint:audit`"


def test_both_stacks_name_both() -> None:
    assert _verb_of_row("licenses") == (
        "`task python:lint:licenses`; `node-lib`: `task node:lint:licenses`"
    )


def test_plain_verbs_unchanged() -> None:
    plain = [c for c in registry.CHECKS if c.verb is None or "{stack}" not in c.verb]
    assert plain
    for c in plain:
        assert _verb_of_row(c.name) == registry._verb_cell(  # pyright: ignore[reportPrivateUsage]
            c.verb, "python"
        )


ENABLED = {
    ("default", ArchetypeName.PYTHON_LIB, 1): frozenset(
        {
            "Adapters check",
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Release",
            "Services, smoke, suites",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "kiln doctor",
            "licenses",
            "lint-imports",
            "pip-audit",
            "pyright strict",
            "pytest",
            "ruff check and format",
            "secret-scan",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("default", ArchetypeName.PYTHON_LIB, 2): frozenset(
        {
            "Adapters check",
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Release",
            "Services, smoke, suites",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "internal-ranges",
            "kiln doctor",
            "licenses",
            "lint-imports",
            "pip-audit",
            "pyright strict",
            "pytest",
            "ruff check and format",
            "secret-scan",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("default", ArchetypeName.NODE_LIB, 1): frozenset(
        {
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Nx lint, test, build",
            "Package tarballs",
            "Release",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "internal-ranges",
            "kiln doctor",
            "licenses",
            "pnpm-audit",
            "secret-scan",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("default", ArchetypeName.DOCS_SITE, 1): frozenset(
        {
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "ci-ok",
            "dependency-review",
            "kiln doctor",
            "secret-scan",
            "zizmor, actionlint",
        }
    ),
    ("on", ArchetypeName.PYTHON_LIB, 1): frozenset(
        {
            "Adapters check",
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Release",
            "Services, smoke, suites",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "kiln doctor",
            "licenses",
            "lint-imports",
            "pip-audit",
            "pyright strict",
            "pytest",
            "release-evidence",
            "ruff check and format",
            "scorecard",
            "secret-scan",
            "umbrella-release",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("on", ArchetypeName.PYTHON_LIB, 2): frozenset(
        {
            "Adapters check",
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Release",
            "Services, smoke, suites",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "internal-ranges",
            "kiln doctor",
            "licenses",
            "lint-imports",
            "pip-audit",
            "pyright strict",
            "pytest",
            "release-evidence",
            "ruff check and format",
            "scorecard",
            "secret-scan",
            "umbrella-release",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("on", ArchetypeName.NODE_LIB, 1): frozenset(
        {
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Nx lint, test, build",
            "Package tarballs",
            "Release",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "internal-ranges",
            "kiln doctor",
            "licenses",
            "pnpm-audit",
            "release-evidence",
            "scorecard",
            "secret-scan",
            "umbrella-release",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("on", ArchetypeName.DOCS_SITE, 1): frozenset(
        {
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "ci-ok",
            "dependency-review",
            "kiln doctor",
            "scorecard",
            "secret-scan",
            "zizmor, actionlint",
        }
    ),
    ("off", ArchetypeName.PYTHON_LIB, 1): frozenset(
        {
            "Adapters check",
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Release",
            "Services, smoke, suites",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "kiln doctor",
            "lint-imports",
            "pip-audit",
            "pyright strict",
            "pytest",
            "ruff check and format",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("off", ArchetypeName.PYTHON_LIB, 2): frozenset(
        {
            "Adapters check",
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Release",
            "Services, smoke, suites",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "internal-ranges",
            "kiln doctor",
            "lint-imports",
            "pip-audit",
            "pyright strict",
            "pytest",
            "ruff check and format",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("off", ArchetypeName.NODE_LIB, 1): frozenset(
        {
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "Nx lint, test, build",
            "Package tarballs",
            "Release",
            "Sonar",
            "ci-ok",
            "dependency-review",
            "internal-ranges",
            "kiln doctor",
            "pnpm-audit",
            "verify-release",
            "zizmor, actionlint",
        }
    ),
    ("off", ArchetypeName.DOCS_SITE, 1): frozenset(
        {
            "Docs deploy",
            "Docs strict build",
            "Markdown, TOML and YAML formatting",
            "ci-ok",
            "dependency-review",
            "kiln doctor",
            "zizmor, actionlint",
        }
    ),
}


def _checks(setting: str) -> dict[str, Any]:
    switchable = registry.configured_names()
    return {
        "default": {},
        "on": dict.fromkeys(switchable, True),
        "off": dict.fromkeys(switchable, False),
    }[setting]


@pytest.mark.parametrize(("setting", "archetype", "members"), list(ENABLED))
def test_enabled_names(setting: str, archetype: str, members: int) -> None:
    ci = _ci(_checks(setting))
    expected = ENABLED[(setting, archetype, members)]
    assert registry.enabled_names(ci, archetype, members) == expected


def test_matrix_docs_site_column_ticks_the_docs_only_checks() -> None:
    ticked = {
        c.name for c in registry.CHECKS if ArchetypeName.DOCS_SITE in c.archetypes
    }
    assert ticked == {
        "Markdown, TOML and YAML formatting",
        "kiln doctor",
        "zizmor, actionlint",
        "Docs strict build",
        "dependency-review",
        "Docs deploy",
        "ci-ok",
        "secret-scan",
        "scorecard",
    }
    lines = registry.render_matrix(None).splitlines()[2:]
    column = [line.split("|")[9].strip() for line in lines]
    assert column.count("yes") == len(ticked)


def test_matrix_for_docs_site_lists_only_its_checks() -> None:
    table = registry.render_matrix(ArchetypeName.DOCS_SITE)
    assert "ruff" not in table
    assert "Sonar" not in table
    assert "`task docs:build`" in table


ARCHETYPES = tuple(archetype for _, archetype in registry.COLUMNS)


def _rendered_root(tmp_path: Path, archetype: str) -> Path:
    if archetype == ArchetypeName.DOCS_SITE:
        return _root(tmp_path, archetype, sonar=False, release="none")
    return _sonar_root(tmp_path, archetype)


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip("|").split(" | ")]


def _rows(archetype: str) -> dict[str, list[str]]:
    """The rows of *archetype*'s own matrix, keyed by check name."""
    lines = registry.render_matrix(archetype).splitlines()[2:]
    checks = registry.for_archetype(archetype)
    return {c.name: _cells(line) for c, line in zip(checks, lines, strict=True)}


def _full_rows(archetype: str) -> list[list[str]]:
    """The rows of the full matrix that are marked for *archetype*."""
    lines = registry.render_matrix(None).splitlines()[2:]
    column = 2 + ARCHETYPES.index(archetype)
    cells = [[c.strip() for c in line.split("|")[1:-1]] for line in lines]
    return [row for row in cells if row[column]]


def _runs(root: Path) -> list[str]:
    return [
        str(step.get("run", ""))
        for job in _ci_jobs(root).values()
        for step in job["steps"]  # type: ignore[attr-defined]
    ]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_services_row_marks_every_archetype_whose_ci_has_the_jobs(
    tmp_path: Path, archetype: str
) -> None:
    runs = "\n".join(_runs(_rendered_root(tmp_path, archetype)))
    has = [
        re.search(pattern, runs) is not None
        for pattern in (
            r"task ci:integration\b",
            r"task ci:smoke -- ",
            r"task ci:suites\b",
        )
    ]
    marked = archetype in _check("Services, smoke, suites").archetypes
    assert has == [marked] * 3


def _strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for value in node.values() for s in _strings(value)]  # pyright: ignore[reportUnknownVariableType]
    if isinstance(node, list):
        return [s for item in node for s in _strings(item)]  # pyright: ignore[reportUnknownVariableType]
    return []


_NX_COMMAND = re.compile(r"pnpm (?:exec )?nx (?:affected|run-many) -t ([^\n]*)")


def _nx_targets(root: Path) -> set[str]:
    """The Nx targets of every command a job of `ci.yml` reaches."""
    graph, namespaces = load_graph(root)
    found: set[str] = set()
    for run in _runs(root):
        passed = run.partition(" -- ")[2].strip()
        for name in TASK_CALL.findall(run):
            for task in reachable_from(name, graph, namespaces):
                for text in _strings(graph.get(task)):
                    for tail in _NX_COMMAND.findall(
                        text.replace("{{.CLI_ARGS}}", passed)
                    ):
                        for word in tail.split():
                            if word.startswith("-"):
                                break
                            found.add(word)
    return found


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_WEB_APP, ArchetypeName.NODE_LIB]
)
def test_the_nx_row_names_the_targets_ci_runs(tmp_path: Path, archetype: str) -> None:
    root = _rendered_root(tmp_path, archetype)
    cycle.apply(root)
    (name,) = [
        cells[0] for cells in _rows(archetype).values() if cells[0].startswith("Nx ")
    ]
    known = {"lint", "test", "build"}
    assert _nx_targets(root) & known == set(re.findall(r"\w+", name)) & known


def test_internal_ranges_says_when_it_runs() -> None:
    ranges = _check("internal-ranges")
    (full,) = [
        _cells(line)[-1]
        for line in registry.render_matrix(None).splitlines()
        if line.startswith("| `internal-ranges` |")
    ]
    assert full == "S in a `node-lib`; D in a `python-lib`: two or more members"
    node = _rows(ArchetypeName.NODE_LIB)["internal-ranges"][-1]
    lib = _rows(ArchetypeName.PYTHON_LIB)["internal-ranges"][-1]
    assert node == "S"
    assert lib == "D: two or more workspace members"
    assert registry.enabled(ranges, _ci({}), ArchetypeName.NODE_LIB, 1)
    assert not registry.enabled(ranges, _ci({}), ArchetypeName.PYTHON_LIB, 1)
    assert registry.enabled(ranges, _ci({}), ArchetypeName.PYTHON_LIB, 2)


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_both_tables_mark_the_same_checks(archetype: str) -> None:
    def check(cell: str) -> list[str]:
        return re.findall(r"[\w-]+", cell)[:2]

    lines = registry.render_matrix(archetype).splitlines()[2:]
    assert [check(_cells(line)[0]) for line in lines] == [
        check(row[0]) for row in _full_rows(archetype)
    ]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_every_task_a_row_names_is_in_the_rendered_ci(
    tmp_path: Path, archetype: str
) -> None:
    root = _rendered_root(tmp_path, archetype)
    tasks = _ci_tasks_text_of(root)["tasks"]
    ci = load_config(root).ci
    members = len(LIB_PACKAGES) if archetype == ArchetypeName.PYTHON_LIB else 1
    for name, cells in _rows(archetype).items():
        if not registry.enabled(_check(name), ci, archetype, members):
            continue
        for task in re.findall(r"task ci:([\w:*-]+)", cells[1]):
            pattern = re.escape(task).replace(r"\*", ".+")
            assert any(re.fullmatch(pattern, t) for t in tasks), (name, task)  # type: ignore[attr-defined]
