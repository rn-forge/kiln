"""A virtual workspace root carries no `[project]` table; a package root keeps it."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import write_config

from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.python.pyproject import (
    drop_root_project,
    reconcile_pyproject,
)
from rn_forge.kiln.constants import ArchetypeName

ROOT = """[project]
name = "repo"
version = "0.1.0"
requires-python = ">=3.12"

[tool.uv.workspace]
members = []
"""

VIRTUAL: dict[str, dict[str, Any]] = {
    ArchetypeName.PYTHON_LIB: {"packages": []},
    ArchetypeName.PYTHON_WEB_API: {"backend": "fastapi"},
    ArchetypeName.PYTHON_WEB_APP: {"backend": "fastapi", "frontend": "angular"},
    ArchetypeName.NODE_LIB: {},
    ArchetypeName.DOCS_SITE: {"sonar": False},
}
PACKAGE = (ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL)


def _config(root: Path, archetype: str) -> KilnConfig:
    write_config(root, archetype, **VIRTUAL.get(archetype, {}))
    return KilnConfig.load(root)


def _root(tmp_path: Path, archetype: str) -> tuple[Path, KilnConfig]:
    config = _config(tmp_path, archetype)
    (tmp_path / "pyproject.toml").write_text(ROOT, encoding="utf-8")
    return tmp_path, config


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("archetype", list(VIRTUAL))
def test_reconcile_writes_no_project_table_on_a_virtual_root(
    tmp_path: Path, archetype: str
) -> None:
    root, config = _root(tmp_path, archetype)

    reconcile_pyproject(root, config, Path("pyproject.toml"))

    document = _toml(root / "pyproject.toml")
    assert "project" not in document
    assert "workspace" in document["tool"]["uv"]
    assert "dependency-groups" in document


@pytest.mark.parametrize("archetype", PACKAGE)
def test_reconcile_keeps_the_project_table_on_a_package_root(
    tmp_path: Path, archetype: str
) -> None:
    root, config = _root(tmp_path, archetype)

    reconcile_pyproject(root, config, Path("pyproject.toml"))

    project = _toml(root / "pyproject.toml")["project"]
    assert project["version"] == "0.1.0"
    assert "requires-python" in project


def test_drop_root_project_removes_the_table_once(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_WEB_APP)
    (root / "pyproject.toml").write_text(
        ROOT + '\n[tool.pyright]\nvenv = ".venv"\n', encoding="utf-8"
    )

    assert drop_root_project(root, config) is True
    assert "project" not in _toml(root / "pyproject.toml")
    after = (root / "pyproject.toml").read_bytes()
    assert drop_root_project(root, config) is False
    assert (root / "pyproject.toml").read_bytes() == after


def test_drop_root_project_leaves_a_package_root_alone(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_TOOL)
    before = (root / "pyproject.toml").read_bytes()

    assert drop_root_project(root, config) is False
    assert (root / "pyproject.toml").read_bytes() == before


def test_apply_removes_the_root_project_table(
    rendered_copy: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_LIB)
    pyproject = root / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "repo"\nversion = "0.1.0"\n\n'
        + pyproject.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    monkeypatch.chdir(root)

    apply()

    assert "project" not in _toml(pyproject)
    members = list((root / "packages").glob("*/pyproject.toml"))
    assert len(members) == 2
    assert all("project" in _toml(member) for member in members)
