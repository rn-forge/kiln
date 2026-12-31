"""The `ci:` tasks that measure coverage in each test leg and combine it for Sonar."""

from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from rn_forge.kiln.config import api_package, internal_packages
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition import cycle
from tests.conftest import requires, write_config
from tests.modules.tasks.support import (
    ARCHETYPES,
    _ci_root,
    _ci_tasks,
    _node_lib_root,
    _root,
    _run_task,
    _web_root,
)
from rn_forge.kiln.composition.manager import load as load_config

PYTHON = [
    *ARCHETYPES,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
]
FILE = 'COVERAGE_FILE="{{.ROOT_DIR}}/.coverage.{{.CLI_ARGS}}"'
RUN = (
    'pytest -q --cov=src --cov-branch --cov-config="{{.ROOT_DIR}}/pyproject.toml"'
    " --cov-fail-under=0 --cov-report="
)


def _extra(archetype: str) -> str:
    return 'frontend = "angular"' if archetype == ArchetypeName.PYTHON_WEB_APP else ""


def test_workspace_test_leg_writes_a_named_data_file(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_LIB)
    last = _ci_tasks(root)["tasks"]["test"]["cmds"][-1]  # type: ignore[index]
    assert FILE in last
    assert RUN in last
    assert '"$@"' in last
    assert "|| [ $? -eq 5 ]" not in last


def test_single_and_web_test_legs_write_a_named_data_file(tmp_path: Path) -> None:
    root = write_config(
        tmp_path / "app",
        ArchetypeName.PYTHON_APP,
        name="demo",
        packages=["packages/core"],
    )
    config = load_config(root)
    (cmd,) = _ci_tasks(root)["tasks"]["test"]["cmds"]  # type: ignore[index]
    (core,) = internal_packages(config)
    assert FILE in cmd
    assert "--cov=demo" in cmd
    assert " --cov-branch " in cmd
    assert f"--cov={core['module']}" in cmd
    assert cmd.rstrip().endswith("--cov-report=")

    web = _web_root(
        tmp_path / "web",
        ArchetypeName.PYTHON_WEB_API,
        "fastapi",
        extra='packages = ["packages/core"]',
    )
    config = load_config(web)
    cmds = _ci_tasks(web)["tasks"]["test"]["cmds"]  # type: ignore[index]
    text = "\n".join(cmds)
    assert "combine" not in text
    assert text.count(RUN) == 2
    for name in (api_package(config), "core"):
        assert f'COVERAGE_FILE="{{{{.ROOT_DIR}}}}/.coverage.{name}"' in text


@pytest.mark.parametrize("archetype", [*PYTHON, ArchetypeName.NODE_LIB])
def test_sonar_coverage_task_by_layout(tmp_path: Path, archetype: str) -> None:
    if archetype == ArchetypeName.NODE_LIB:
        root = _node_lib_root(tmp_path / "plain")
    else:
        root = _ci_root(tmp_path / "plain", archetype, _extra(archetype))
    tasks = _ci_tasks(root)["tasks"]
    if archetype == ArchetypeName.NODE_LIB:
        assert "sonar:coverage" not in tasks
        return
    cmds = tasks["sonar:coverage"]["cmds"]  # type: ignore[index]
    tail = ["uv run coverage combine", "uv run coverage xml -o coverage.xml"]
    if archetype == ArchetypeName.PYTHON_LIB:
        (script,) = cmds
        lines = [line.strip() for line in script.splitlines() if line.strip()]
        assert lines[-2:] == tail
        for needle in (
            "jq -r '.[].dir'",
            "packages/alpha packages/beta",
            RUN,
            "|| [ $? -eq 5 ]",
        ):
            assert needle in script
    else:
        assert cmds == tail
    off = _ci_root(tmp_path / "off", archetype, _extra(archetype))
    config = off / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + '\n[tasks]\n[tasks.command_overrides]\n"python:test:coverage" = "echo hi"\n',
        encoding="utf-8",
    )
    assert "sonar:coverage" not in _ci_tasks(off)["tasks"]  # type: ignore[operator]


STUB = """#!/bin/sh
echo "$@" >> "$UV_LOG"
shift
D=""
while [ $# -gt 0 ]; do
  case "$1" in
    --directory) D="$2"; shift 2 ;;
    --package) shift 2 ;;
    *) break ;;
  esac
done
case "$1" in ruff|pyright) exit 0 ;; esac
if [ -n "$D" ]; then cd "$D"; fi
exec "$@"
"""

MODULE = """def f(x):
    if x:
        first = 1
        return first
    else:
        second = 2
        return second
"""


def _package_root(base: Path) -> Path:
    root = write_config(
        base,
        ArchetypeName.PYTHON_LIB,
        name="demo",
        packages=["packages/alpha", "packages/beta"],
    )
    cycle.apply(root)
    (root / "pyproject.toml").write_text(
        "[tool.coverage.run]\nbranch = false\n", encoding="utf-8"
    )
    for name in ("alpha", "beta"):
        package = root / "packages" / name
        (package / "src" / name).mkdir(parents=True, exist_ok=True)
        (package / "src" / name / "__init__.py").write_text(MODULE, encoding="utf-8")
        (package / "tests").mkdir(exist_ok=True)
        (package / "pyproject.toml").write_text(
            '[tool.pytest.ini_options]\naddopts = "-n 2"\n', encoding="utf-8"
        )
        (package / "tests" / f"test_{name}.py").write_text(
            f"from {name} import f\n\n\ndef test_f():\n    assert f(True) == 1\n",
            encoding="utf-8",
        )
    return root


def _env(tmp_path: Path, root: Path, log: Path) -> dict[str, str]:
    stub = tmp_path / "bin"
    stub.mkdir(exist_ok=True)
    uv = stub / "uv"
    uv.write_text(STUB, encoding="utf-8")
    uv.chmod(0o755)
    sources = os.pathsep.join(
        str(root / "packages" / name / "src") for name in ("alpha", "beta")
    )
    return {
        "PATH": os.pathsep.join(
            [str(stub), str(Path(sys.executable).parent), os.environ["PATH"]]
        ),
        "PYTHONPATH": sources,
        "UV_LOG": str(log),
    }


def _covered(root: Path) -> dict[str, set[int]]:
    tree = ET.parse(root / "coverage.xml").getroot()
    sources = [Path(s.text or "") for s in tree.iter("source")]
    covered: dict[str, set[int]] = {}
    for cls in tree.iter("class"):
        name = cls.attrib["filename"]
        path = next((s / name for s in sources if (s / name).exists()), Path(name))
        lines = {
            int(line.attrib["number"])
            for line in cls.iter("line")
            if int(line.attrib["hits"]) > 0
        }
        covered[str(path.resolve().relative_to(root.resolve()))] = lines
    return covered


def _branches(root: Path) -> tuple[str, str]:
    report = ET.parse(root / "coverage.xml").getroot()
    return report.attrib["branches-covered"], report.attrib["branches-valid"]


@requires("task", "jq")
def test_split_coverage_matches_one_run(tmp_path: Path) -> None:
    split = _package_root(tmp_path / "split")
    one = _package_root(tmp_path / "one")
    split_log = tmp_path / "split.log"
    one_log = tmp_path / "one.log"
    env = _env(tmp_path, split, split_log)
    leg = _run_task(
        split,
        "ci:test",
        "--",
        "alpha",
        env={**env, "PACKAGE_DIR": "packages/alpha", "PYTEST_ARGS": ""},
    )
    assert leg.returncode == 0, leg.stdout + leg.stderr
    before = len(split_log.read_text(encoding="utf-8").splitlines())
    fallback = _run_task(
        split,
        "ci:sonar:coverage",
        env={**env, "SELECTED": '[{"name":"alpha","dir":"packages/alpha"}]'},
    )
    assert fallback.returncode == 0, fallback.stdout + fallback.stderr
    after = split_log.read_text(encoding="utf-8").splitlines()[before:]
    runs = [line for line in after if "--cov=src" in line]
    assert len(runs) == 1
    assert "--package beta" in runs[0]
    assert not any("--package alpha" in line for line in after)

    whole = _run_task(one, "test:coverage", env=_env(tmp_path, one, one_log))
    assert whole.returncode == 0, whole.stdout + whole.stderr

    got, want = _covered(split), _covered(one)
    assert got == want
    assert "packages/alpha/src/alpha/__init__.py" in got
    assert "packages/beta/src/beta/__init__.py" in got
    # The fixture's `branch = false` loses to the flag, in every leg.
    assert _branches(split) == _branches(one) == ("2", "4")


@requires("task", "jq")
def test_a_coverage_threshold_does_not_fail_one_package(tmp_path: Path) -> None:
    root = _package_root(tmp_path / "root")
    (root / "pyproject.toml").write_text(
        "[tool.coverage.report]\nfail_under = 99\n", encoding="utf-8"
    )
    leg = _run_task(
        root,
        "ci:test",
        "--",
        "alpha",
        env={
            **_env(tmp_path, root, tmp_path / "uv.log"),
            "PACKAGE_DIR": "packages/alpha",
            "PYTEST_ARGS": "",
        },
    )
    assert leg.returncode == 0, leg.stdout + leg.stderr
