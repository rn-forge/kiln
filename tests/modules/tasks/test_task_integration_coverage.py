"""The `ci:integration` and `ci:suites` tasks measure coverage for Sonar."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from rn_forge.kiln.devops import integration
from rn_forge.kiln.devops.ci import Package
from rn_forge.kiln.constants import ArchetypeName
from tests.conftest import requires, write_config
from tests.modules.tasks.support import _ci_root, _ci_tasks, _run_task, _web_root
from tests.modules.tasks.test_task_sonar_coverage import (
    PYTHON,
    _branches,
    _covered,
    _env,
    _extra,
    _package_root,
)

WITH = "{{.DEVOPS}} integration --coverage {{.CLI_ARGS}}"
WITHOUT = "{{.DEVOPS}} integration {{.CLI_ARGS}}"
DATA = 'COVERAGE_FILE="{{.ROOT_DIR}}/.coverage.suite.$SUITE_NAME"'


def _override(root: Path) -> Path:
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + '\n[tasks]\n[tasks.command_overrides]\n"python:test:coverage" = "echo hi"\n',
        encoding="utf-8",
    )
    return root


def _suites(root: Path) -> str:
    (script,) = _ci_tasks(root)["tasks"]["suites"]["cmds"]  # type: ignore[index]
    return script


@pytest.mark.parametrize("archetype", PYTHON)
def test_ci_integration_passes_the_flag_only_with_reuse(
    tmp_path: Path, archetype: str
) -> None:
    root = _ci_root(tmp_path / "on", archetype, _extra(archetype))
    assert _ci_tasks(root)["tasks"]["integration"]["cmds"] == [WITH]  # type: ignore[index]
    off = _override(_ci_root(tmp_path / "off", archetype, _extra(archetype)))
    assert _ci_tasks(off)["tasks"]["integration"]["cmds"] == [WITHOUT]  # type: ignore[index]


def test_ci_suites_runs_under_coverage_over_every_source(tmp_path: Path) -> None:
    lib = _ci_root(tmp_path / "lib", ArchetypeName.PYTHON_LIB)
    script = _suites(lib)
    assert DATA in script
    assert " --cov-branch " in script
    assert " --cov=packages/alpha/src --cov=packages/beta/src " in script
    assert script.rstrip().endswith('--cov-report= "$@"')

    app = write_config(
        tmp_path / "app",
        ArchetypeName.PYTHON_APP,
        name="demo",
        packages=["packages/core"],
    )
    assert " --cov=src --cov=packages/core/src " in _suites(app)

    web = _web_root(
        tmp_path / "web",
        ArchetypeName.PYTHON_WEB_API,
        "fastapi",
        extra='packages = ["packages/x"]',
    )
    assert " --cov=apps/api/src --cov=packages/x/src " in _suites(web)

    off = _override(_ci_root(tmp_path / "off", ArchetypeName.PYTHON_LIB))
    assert _suites(off).rstrip().endswith('uv run pytest "$@"')
    assert "coverage" not in _suites(off)


@requires("task", "jq")
def test_integration_data_file_reaches_the_combined_report(tmp_path: Path) -> None:
    root = _package_root(tmp_path / "root")
    log = tmp_path / "uv.log"
    base = _env(tmp_path, root, log)

    def runner(
        command: list[str],
        env: dict[str, str] | None = None,
        capture: bool = False,
    ):  # noqa: ANN202
        return integration.subprocess_runner(command, {**base, **(env or {})}, capture)

    package = Package("alpha", "packages/alpha", "alpha")
    cwd = Path.cwd()
    os.chdir(root)
    try:
        code = integration.run(package, runner, [], coverage_root=root)
    finally:
        os.chdir(cwd)
    assert code == 0
    assert (root / ".coverage.alpha.integration").exists()
    result = _run_task(
        root,
        "ci:sonar:coverage",
        env={
            **base,
            "SELECTED": '[{"name":"alpha","dir":"packages/alpha"},'
            '{"name":"beta","dir":"packages/beta"}]',
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr
    covered = _covered(root)
    assert covered["packages/alpha/src/alpha/__init__.py"]
    assert _branches(root) == ("1", "2")
    assert "packages/beta/src/beta/__init__.py" not in covered
