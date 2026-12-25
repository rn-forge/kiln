"""The public task surface, read from the rendered task files."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from tests.conftest import LIB_PACKAGES, write_config

from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.tasks import TASKS, surface
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

CELLS = (
    (ArchetypeName.PYTHON_APP, ""),
    (ArchetypeName.PYTHON_TOOL, ""),
    (ArchetypeName.PYTHON_LIB, ""),
    (ArchetypeName.PYTHON_WEB_API, ""),
    (ArchetypeName.PYTHON_WEB_APP, "angular"),
    (ArchetypeName.NODE_LIB, ""),
)


def _root(tmp_path: Path, archetype: str, frontend: str) -> Path:
    web = archetype.startswith("python-web")
    return write_config(
        tmp_path,
        archetype,
        name="demo",
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
        backend="fastapi" if web else None,
        frontend=frontend or None,
    )


def _run_task(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "KILN_DOCTOR_FULL"}
    return subprocess.run(
        ["task", *args], cwd=root, capture_output=True, text=True, check=False, env=env
    )


@pytest.mark.parametrize(("archetype", "frontend"), CELLS, ids=[c[0] for c in CELLS])
def test_surface_is_what_task_lists(
    tmp_path: Path, archetype: str, frontend: str
) -> None:
    root = _root(tmp_path, archetype, frontend)
    cycle.apply(root)
    result = _run_task(root, "--list", "--json")
    assert result.returncode == 0, result.stderr
    listed = {
        (entry["name"], entry["desc"]) for entry in json.loads(result.stdout)["tasks"]
    }
    public = surface.public_tasks(load_config(root))
    assert {(t.name, t.desc) for t in public} == listed
    assert [t.name for t in public] == sorted(t.name for t in public)
    assert any(t.name.startswith("ci:") for t in public)


def test_the_tasks_module_lists_the_public_surface(tmp_path: Path) -> None:
    config = load_config(_root(tmp_path, *CELLS[0]))

    assert TASKS.public_tasks(config) == surface.public_tasks(config)
