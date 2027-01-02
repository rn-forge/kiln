"""Every gate verb of a web archetype covers its internal packages."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.config import api_package
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.tasks import TASKS
from tests.conftest import write_config
from tests.modules.tasks.support import pytest_line
from tests.modules.tasks.test_task_archetypes import _ruff_commands, _run_commands
from rn_forge.kiln.composition.manager import load as load_config

PACKAGES = ["packages/render-engine", "packages/compositor"]
WEB_ARCHETYPES = (ArchetypeName.PYTHON_WEB_APP, ArchetypeName.PYTHON_WEB_API)
TESTS = "$(test -d {d}/tests && echo tests)"


def _root(
    tmp_path: Path, archetype: str, packages: list[str] | None = PACKAGES
) -> Path:
    return write_config(
        tmp_path,
        archetype,
        name="demo",
        backend="fastapi",
        frontend="angular" if archetype == ArchetypeName.PYTHON_WEB_APP else None,
        packages=packages,
    )


def _line(d: str, name: str, tool: str) -> str:
    return f"uv run --directory {d} --package {name} {tool} src {TESTS.format(d=d)}"


def _script_lines(check: str, fmt: str) -> list[str]:
    return [
        f"if test -d scripts; then uv run {tool} scripts; fi" for tool in (check, fmt)
    ]


def _api_lines(root: Path, task: str) -> list[str]:
    return _ruff_commands(root, task)[:2]


@pytest.mark.parametrize("archetype", WEB_ARCHETYPES)
@pytest.mark.parametrize(
    ("task", "first", "second"),
    [
        ("lint", "ruff check", "ruff format --check"),
        ("format", "ruff check --fix", "ruff format"),
    ],
)
def test_lint_and_format_cover_each_package(
    tmp_path: Path, archetype: str, task: str, first: str, second: str
) -> None:
    root = _root(tmp_path, archetype)
    expected = _api_lines(root, task)
    for d in PACKAGES:
        name = Path(d).name
        expected += [_line(d, name, first), _line(d, name, second)]
    expected += _script_lines(first, second)
    assert _ruff_commands(root, task) == expected
    assert _ruff_commands(root, task)[2] == _line(
        "packages/render-engine", "render-engine", first
    )


@pytest.mark.parametrize("archetype", WEB_ARCHETYPES)
def test_typecheck_and_test_cover_each_package(tmp_path: Path, archetype: str) -> None:
    root = _root(tmp_path, archetype)
    typecheck = _ruff_commands(root, "typecheck")
    assert typecheck[-1].endswith("--package compositor pyright src")
    test = _ruff_commands(root, "test")
    assert test[1] == pytest_line(
        "run --directory packages/render-engine --package render-engine pytest",
        "packages/render-engine",
    )
    assert [("{{.CLI_ARGS}}" in c) for c in test] == [True, False, False]


@pytest.mark.parametrize("archetype", WEB_ARCHETYPES)
def test_coverage_writes_one_data_file_per_member_then_combines(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    cmds = _ruff_commands(root, "test:coverage")
    data = [c for c in cmds if "COVERAGE_FILE=" in c]
    assert len(data) == 3
    assert all(" --cov=src --cov-branch " in c for c in data)
    assert [c.split(".coverage.")[1].split('"')[0] for c in data] == [
        api_package(load_config(root)),
        "render-engine",
        "compositor",
    ]
    assert cmds[-2:] == [
        "uv run coverage combine",
        "uv run coverage xml -o coverage.xml",
    ]
    assert cmds.index(data[2]) + 1 == len(cmds) - 2


@pytest.mark.parametrize("archetype", WEB_ARCHETYPES)
def test_ruff_runs_in_each_package(tmp_path: Path, archetype: str) -> None:
    root = _root(tmp_path, archetype)
    api = tmp_path / load_config(root).settings.api_dir  # type: ignore[union-attr]
    files = {
        api / "src/demo_api/__init__.py": "",
        tmp_path
        / "packages/render-engine/src/render_engine/__init__.py": "import os\n",
        tmp_path / "packages/compositor/src/compositor/__init__.py": "",
    }
    for path, text in files.items():
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    lint = _ruff_commands(root, "lint")
    assert _run_commands(root, lint) != 0
    (tmp_path / "packages/render-engine/src/render_engine/__init__.py").write_text(
        "", encoding="utf-8"
    )
    assert _run_commands(root, lint) == 0


@pytest.mark.parametrize("archetype", WEB_ARCHETYPES)
def test_no_packages_renders_today_s_tasks(tmp_path: Path, archetype: str) -> None:
    def tasks(root: Path) -> str:
        return {a.path: a.content for a in TASKS.artifacts(load_config(root), root)}[
            "tasks/python.yml"
        ]

    empty = _root(tmp_path / "a", archetype, [])
    absent = _root(tmp_path / "b", archetype, None)
    assert tasks(empty) == tasks(absent)


APP_ARCHETYPES = (ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL)
APP_PACKAGES = ["packages/core", "packages/render-engine"]


def _app_root(
    tmp_path: Path, archetype: str, packages: list[str] | None = APP_PACKAGES
) -> Path:
    return write_config(tmp_path, archetype, name="demo", packages=packages)


@pytest.mark.parametrize("archetype", APP_ARCHETYPES)
@pytest.mark.parametrize(
    ("task", "check", "fmt"),
    [
        ("lint", "ruff check", "ruff format --check"),
        ("format", "ruff check --fix", "ruff format"),
    ],
)
def test_app_lint_and_format_cover_each_package(
    tmp_path: Path, archetype: str, task: str, check: str, fmt: str
) -> None:
    root = _app_root(tmp_path, archetype)
    folders = "src $(test -d tests && echo tests) $(test -d scripts && echo scripts)"
    expected = [f"uv run {check} {folders}", f"uv run {fmt} {folders}"]
    for d, name in (
        ("packages/core", "core"),
        ("packages/render-engine", "render-engine"),
    ):
        expected += [_line(d, name, check), _line(d, name, fmt)]
    assert _ruff_commands(root, task) == expected


@pytest.mark.parametrize("archetype", APP_ARCHETYPES)
def test_app_typecheck_covers_each_package(tmp_path: Path, archetype: str) -> None:
    root = _app_root(tmp_path, archetype)
    assert _ruff_commands(root, "typecheck") == [
        "uv run pyright src",
        "uv run --directory packages/core --package core pyright src",
        "uv run --directory packages/render-engine --package render-engine pyright src",
    ]


@pytest.mark.parametrize("archetype", APP_ARCHETYPES)
@pytest.mark.parametrize("packages", [APP_PACKAGES, []])
def test_app_test_runs_once_from_the_root(
    tmp_path: Path, archetype: str, packages: list[str]
) -> None:
    root = _app_root(tmp_path, archetype, packages)
    assert _ruff_commands(root, "test") == [
        pytest_line("run pytest", args=" {{.CLI_ARGS}}")
    ]


@pytest.mark.parametrize("archetype", APP_ARCHETYPES)
def test_app_coverage_measures_each_package(tmp_path: Path, archetype: str) -> None:
    root = _app_root(tmp_path, archetype)
    assert _ruff_commands(root, "test:coverage") == [
        "uv run pytest -q --cov=demo --cov=core --cov=render_engine"
        " --cov-branch --cov-report=xml:coverage.xml"
    ]


@pytest.mark.parametrize("archetype", APP_ARCHETYPES)
def test_app_ruff_runs_in_each_package(tmp_path: Path, archetype: str) -> None:
    root = _app_root(tmp_path, archetype)
    files = {
        tmp_path / "src/demo/__init__.py": "",
        tmp_path / "packages/core/src/core/__init__.py": "import os\n",
        tmp_path / "packages/render-engine/src/render_engine/__init__.py": "",
    }
    for path, text in files.items():
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    lint = _ruff_commands(root, "lint")
    assert _run_commands(root, lint) != 0
    (tmp_path / "packages/core/src/core/__init__.py").write_text("", encoding="utf-8")
    assert _run_commands(root, lint) == 0


@pytest.mark.parametrize("archetype", APP_ARCHETYPES)
def test_app_no_packages_renders_today_s_tasks(tmp_path: Path, archetype: str) -> None:
    def tasks(root: Path) -> str:
        return {a.path: a.content for a in TASKS.artifacts(load_config(root), root)}[
            "tasks/python.yml"
        ]

    empty = _app_root(tmp_path / "a", archetype, [])
    absent = _app_root(tmp_path / "b", archetype, None)
    assert tasks(empty) == tasks(absent)
