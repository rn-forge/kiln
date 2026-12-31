"""`workspace:test` skips the tests when they have passed on the same code."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.composition import cycle
from tests.conftest import requires
from tests.modules.tasks.support import _root, _run_task

TASKFILE = """
version: "3"
includes:
  workspace: tasks/workspace.yml
tasks:
  gate:
    cmds:
      - task: workspace:test
  quick:
    cmds:
      - task: workspace:test:quick
  test:
    cmds:
      - echo tests{{if .SKIP_SLOW}} {{.SKIP_SLOW}}{{end}} >> "$LOG"
      - '[ -z "$FAIL" ]'
"""

DEVOPS = """#!/bin/sh
echo "$@" >> "$LOG"
if [ "$2" = key ]; then printf '%s' "$KEY"; fi
"""


def _gate(
    tmp_path: Path,
    key: str,
    *args: str,
    fail: str = "",
    task: str = "gate",
    env: dict[str, str] | None = None,
) -> tuple[int, list[str]]:
    root = _root(tmp_path / "repo")
    cycle.apply(root)
    (root / "Taskfile.yml").write_text(TASKFILE, encoding="utf-8")
    script = tmp_path / "devops"
    script.write_text(DEVOPS, encoding="utf-8")
    script.chmod(0o755)
    log = tmp_path / "log"
    log.touch()
    result = _run_task(
        root,
        task,
        f"DEVOPS={script}",
        *args,
        env={"LOG": str(log), "KEY": key, "FAIL": fail, **(env or {})},
    )
    return result.returncode, log.read_text(encoding="utf-8").splitlines()


@requires("task")
@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("abc", ["tested key", "tests", "tested store abc"]),
        ("passed", ["tested key", "tested suites"]),
        ("", ["tested key", "tests"]),
    ],
)
def test_the_key_decides_what_runs(
    tmp_path: Path, key: str, expected: list[str]
) -> None:
    assert _gate(tmp_path, key) == (0, expected)


@requires("task")
def test_a_failing_test_is_not_stored(tmp_path: Path) -> None:
    status, log = _gate(tmp_path, "abc", fail="1")
    assert status != 0
    assert log == ["tested key", "tests"]


@requires("task")
def test_words_after_the_dashes_leave_the_memory_alone(tmp_path: Path) -> None:
    assert _gate(tmp_path, "passed", "--", "-m", "not slow") == (0, ["tests"])


@requires("task")
@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("abc", ["tested key", "tests true"]),
        ("passed", ["tested key", "tested suites --quick"]),
    ],
)
def test_the_quick_gate_uses_the_memory_and_adds_nothing(
    tmp_path: Path, key: str, expected: list[str]
) -> None:
    assert _gate(tmp_path, key, task="quick") == (0, expected)


@requires("task")
@pytest.mark.parametrize(
    ("args", "env"),
    [([], {"SKIP_SLOW": "1"}), (["SKIP_SLOW=1"], {})],
    ids=["environment", "command-line"],
)
def test_the_full_gate_cannot_be_told_to_leave_tests_out(
    tmp_path: Path, args: list[str], env: dict[str, str]
) -> None:
    assert _gate(tmp_path, "abc", *args, env=env) == (
        0,
        ["tested key", "tests", "tested store abc"],
    )
