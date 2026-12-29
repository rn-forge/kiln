"""`lint` and `format` run ruff on the top folder's `scripts/`."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.constants import ArchetypeName
from tests.conftest import write_config
from tests.modules.tasks.support import _root, _web_root
from tests.modules.tasks.test_task_archetypes import (
    QUALITY_ARCHETYPES,
    _quality_root,
    _ran,
    _ruff_commands,
    _run_commands,
)


def _cell(tmp_path: Path, archetype: str, packages: list[str]) -> Path:
    if archetype == ArchetypeName.PYTHON_LIB:
        return write_config(tmp_path, archetype, name="demo", packages=packages)
    if archetype == ArchetypeName.PYTHON_WEB_API:
        return _web_root(tmp_path, archetype, "fastapi")
    if archetype == ArchetypeName.PYTHON_WEB_APP:
        return _web_root(tmp_path, archetype, "fastapi", extra='frontend = "angular"')
    return _root(tmp_path, archetype)


@pytest.mark.parametrize(
    ("archetype", "packages"),
    [
        (ArchetypeName.PYTHON_APP, []),
        (ArchetypeName.PYTHON_TOOL, []),
        (ArchetypeName.PYTHON_WEB_API, []),
        (ArchetypeName.PYTHON_WEB_APP, []),
        (ArchetypeName.PYTHON_LIB, []),
        (ArchetypeName.PYTHON_LIB, ["packages/alpha"]),
        (ArchetypeName.PYTHON_LIB, ["packages/alpha", "packages/beta"]),
    ],
)
@pytest.mark.parametrize("task", ["lint", "format"])
def test_lint_and_format_reach_the_scripts_folder_once(
    tmp_path: Path, archetype: str, packages: list[str], task: str
) -> None:
    root = _cell(tmp_path, archetype, packages)

    scripted = [c for c in _ruff_commands(root, task) if "scripts" in c]

    assert len([c for c in scripted if "ruff check" in c]) == 1
    assert len([c for c in scripted if "ruff format" in c]) == 1
    assert len(scripted) == 2
    assert not [c for c in scripted if "--directory" in c]


def test_a_fault_in_a_script_fails_lint(tmp_path: Path) -> None:
    root, _ = _quality_root(tmp_path, ArchetypeName.PYTHON_TOOL)
    script = root / "scripts" / "x.py"
    script.parent.mkdir()
    script.write_text("import os\n", encoding="utf-8")
    lint = _ruff_commands(root, "lint")

    failed = _ran(root, lint)

    assert failed.returncode != 0
    assert "scripts/x.py" in failed.stdout + failed.stderr
    script.write_text("x = 1\n", encoding="utf-8")
    assert _run_commands(root, lint) == 0


@pytest.mark.parametrize("archetype", QUALITY_ARCHETYPES)
@pytest.mark.parametrize("shell_only", [False, True])
def test_lint_passes_with_no_script(
    tmp_path: Path, archetype: str, shell_only: bool
) -> None:
    root, _ = _quality_root(tmp_path, archetype)
    if shell_only:
        (root / "scripts").mkdir()
        (root / "scripts" / "run.sh").write_text("echo hi\n", encoding="utf-8")

    for task in ("lint", "format"):
        assert _run_commands(root, _ruff_commands(root, task)) == 0, task
