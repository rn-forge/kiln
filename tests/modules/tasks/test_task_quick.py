"""The root `test`, asked to leave out the tests marked `slow`."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from rn_forge.kiln.composition import cycle
from rn_forge.kiln.constants import ArchetypeName
from tests.conftest import LIB_PACKAGES, requires, write_config
from tests.modules.tasks.support import _root, _run_task

UV = """#!/bin/sh
echo "$@" >> "$LOG"
exit "${UV_STATUS:-0}"
"""

DEVOPS = """#!/bin/sh
echo "not slow"
"""

ARCHETYPES = (
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_LIB,
)


def _render(tmp_path: Path, archetype: str, extra: str = "") -> Path:
    root = tmp_path / "repo"
    if archetype == ArchetypeName.PYTHON_WEB_API:
        write_config(
            root,
            archetype,
            name="demo",
            backend="fastapi",
            packages=["packages/core"],
            tail=extra,
        )
    elif archetype == ArchetypeName.PYTHON_LIB:
        write_config(root, archetype, name="demo", packages=LIB_PACKAGES, tail=extra)
    else:
        _root(root, archetype, extra=extra)
    cycle.apply(root)
    return root


def _test(
    tmp_path: Path, root: Path, *args: str, status: int = 0
) -> tuple[int, list[str]]:
    tools = tmp_path / "bin"
    tools.mkdir(exist_ok=True)
    for name, body in (("uv", UV), ("devops", DEVOPS)):
        script = tools / name
        script.write_text(body, encoding="utf-8")
        script.chmod(0o755)
    log = tmp_path / "log"
    log.write_text("", encoding="utf-8")
    result = _run_task(
        root,
        "test",
        f"DEVOPS={tools / 'devops'}",
        *args,
        env={
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
            "LOG": str(log),
            "UV_STATUS": str(status),
        },
    )
    return result.returncode, log.read_text(encoding="utf-8").splitlines()


@requires("task")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_every_pytest_call_leaves_out_the_slow_tests(
    tmp_path: Path, archetype: str
) -> None:
    root = _render(tmp_path, archetype)
    status, calls = _test(tmp_path, root, "SKIP_SLOW=true")
    assert status == 0
    assert len(calls) == (1 if archetype == ArchetypeName.PYTHON_TOOL else 2)
    assert all("pytest -q -m not slow" in call for call in calls), calls
    assert _test(tmp_path, root, "SKIP_SLOW=true", status=5)[0] == 0
    assert _test(tmp_path, root, "SKIP_SLOW=true", status=1)[0] != 0


@requires("task")
@pytest.mark.parametrize(
    ("archetype", "expected"),
    [
        (ArchetypeName.PYTHON_TOOL, ["run pytest -q"]),
        (
            ArchetypeName.PYTHON_WEB_API,
            [
                "run --directory apps/api --package demo-api pytest -q",
                "run --directory packages/core --package core pytest -q",
            ],
        ),
        (
            ArchetypeName.PYTHON_LIB,
            [
                "run --directory packages/alpha --package alpha pytest -q",
                "run --directory packages/beta --package beta pytest -q",
            ],
        ),
    ],
)
def test_without_the_variable_the_calls_are_unchanged(
    tmp_path: Path, archetype: str, expected: list[str]
) -> None:
    root = _render(tmp_path, archetype)
    assert _test(tmp_path, root) == (0, expected)


@requires("task")
def test_the_full_run_fails_when_no_test_is_left(tmp_path: Path) -> None:
    root = _render(tmp_path, ArchetypeName.PYTHON_TOOL)
    assert _test(tmp_path, root, status=5)[0] != 0


@requires("task")
def test_an_overridden_test_command_runs_as_it_is(tmp_path: Path) -> None:
    root = _render(
        tmp_path,
        ArchetypeName.PYTHON_TOOL,
        '\n[tasks]\n[tasks.command_overrides]\n"python:test" = "uv mine"\n',
    )
    assert _test(tmp_path, root, "SKIP_SLOW=true") == (0, ["mine"])


@requires("task")
@pytest.mark.parametrize("status", [0, 5])
def test_a_named_package_is_the_only_one_tested(tmp_path: Path, status: int) -> None:
    root = _render(tmp_path, ArchetypeName.PYTHON_LIB)
    assert _test(tmp_path, root, "SKIP_SLOW=true", "--", "beta", status=status) == (
        0,
        ["run --directory packages/beta --package beta pytest -q -m not slow"],
    )
