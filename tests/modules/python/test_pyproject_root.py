"""A virtual workspace root carries no `[project]` table and pins ruff's target version; a package root keeps its `[project]` table."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import write_config

from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.config import KilnConfig
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.kiln.modules.python.pyproject import (
    RUFF_TARGET,
    drop_root_project,
    pin_ruff_target,
    reconcile_pyproject,
)
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.composition.tooling import root_groups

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
    return load_config(root)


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

    reconcile_pyproject(root, config, Path("pyproject.toml"), root_groups(config))

    document = _toml(root / "pyproject.toml")
    assert "project" not in document
    assert "workspace" in document["tool"]["uv"]
    assert "dependency-groups" in document


@pytest.mark.parametrize("archetype", PACKAGE)
def test_reconcile_keeps_the_project_table_on_a_package_root(
    tmp_path: Path, archetype: str
) -> None:
    root, config = _root(tmp_path, archetype)

    reconcile_pyproject(root, config, Path("pyproject.toml"), root_groups(config))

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


def test_ruff_target_follows_the_python_version() -> None:
    assert RUFF_TARGET == "py314"


@pytest.mark.parametrize("archetype", list(VIRTUAL))
def test_reconcile_pins_ruff_target_on_a_virtual_root(
    tmp_path: Path, archetype: str
) -> None:
    root, config = _root(tmp_path, archetype)

    reconcile_pyproject(root, config, Path("pyproject.toml"), root_groups(config))

    ruff = _toml(root / "pyproject.toml")["tool"]["ruff"]
    assert ruff["target-version"] == RUFF_TARGET
    assert "per-file-ignores" in ruff["lint"]


@pytest.mark.parametrize("archetype", PACKAGE)
def test_reconcile_leaves_ruff_target_unset_on_a_package_root(
    tmp_path: Path, archetype: str
) -> None:
    root, config = _root(tmp_path, archetype)

    reconcile_pyproject(root, config, Path("pyproject.toml"), root_groups(config))

    assert "target-version" not in _toml(root / "pyproject.toml")["tool"]["ruff"]


_BARE = '[tool.uv.workspace]\nmembers = []\n\n[tool.ruff.lint]\nextend-select = ["S"]\n'


def test_pin_ruff_target_sets_it_once(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_WEB_APP)
    path = root / "pyproject.toml"
    path.write_text(_BARE, encoding="utf-8")

    assert pin_ruff_target(root, config) is True

    text = path.read_text(encoding="utf-8")
    assert _toml(path)["tool"]["ruff"]["target-version"] == RUFF_TARGET
    assert text.index("[tool.ruff]\n") < text.index("[tool.ruff.lint]")
    after = path.read_bytes()
    assert pin_ruff_target(root, config) is False
    assert path.read_bytes() == after


def test_pin_ruff_target_corrects_a_stale_value(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_WEB_APP)
    path = root / "pyproject.toml"
    path.write_text(
        _BARE + '\n[tool.ruff]\ntarget-version = "py312"\n', encoding="utf-8"
    )

    assert pin_ruff_target(root, config) is True
    assert _toml(path)["tool"]["ruff"]["target-version"] == RUFF_TARGET


def _with_target(root: Path, value: str) -> Path:
    path = root / "pyproject.toml"
    path.write_text(
        _BARE + f'\n[tool.ruff]\ntarget-version = "{value}"\n', encoding="utf-8"
    )
    return path


def test_pin_ruff_target_keeps_a_newer_value(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_WEB_APP)
    path = _with_target(root, "py399")
    before = path.read_bytes()

    assert pin_ruff_target(root, config) is False
    assert path.read_bytes() == before


def test_pin_ruff_target_replaces_a_value_it_cannot_read(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_WEB_APP)
    path = _with_target(root, "latest")

    assert pin_ruff_target(root, config) is True
    assert _toml(path)["tool"]["ruff"]["target-version"] == RUFF_TARGET


@pytest.mark.parametrize("archetype", list(VIRTUAL))
def test_reconcile_keeps_a_newer_ruff_target(tmp_path: Path, archetype: str) -> None:
    root, config = _root(tmp_path, archetype)
    path = root / "pyproject.toml"
    path.write_text(
        ROOT + '\n[tool.ruff]\ntarget-version = "py399"\n', encoding="utf-8"
    )

    reconcile_pyproject(root, config, Path("pyproject.toml"), root_groups(config))

    assert _toml(path)["tool"]["ruff"]["target-version"] == "py399"


def test_pin_ruff_target_leaves_a_package_root_alone(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_TOOL)
    before = (root / "pyproject.toml").read_bytes()

    assert pin_ruff_target(root, config) is False
    assert (root / "pyproject.toml").read_bytes() == before


def test_apply_pins_ruff_target_on_the_virtual_root(
    rendered_copy: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_LIB)
    pyproject = root / "pyproject.toml"
    document = DocumentUtils.read_document(pyproject)
    document["tool"]["ruff"].pop("target-version", None)
    DocumentUtils.write_document(pyproject, document)
    monkeypatch.chdir(root)

    apply()

    assert _toml(pyproject)["tool"]["ruff"]["target-version"] == RUFF_TARGET
    for member in (root / "packages").glob("*/pyproject.toml"):
        assert "target-version" not in _toml(member).get("tool", {}).get("ruff", {})


@pytest.mark.parametrize("archetype", [ArchetypeName.NODE_LIB, ArchetypeName.DOCS_SITE])
def test_apply_upgrades_an_old_no_package_root(
    rendered_copy: Callable[..., Path],
    monkeypatch: pytest.MonkeyPatch,
    archetype: str,
) -> None:
    root = rendered_copy(archetype)
    pyproject = root / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "repo"\nversion = "0.1.0"\nrequires-python = ">=3.14"\n\n'
        '[tool.pyright]\ntypeCheckingMode = "strict"\n\n'
        '[tool.ruff.lint.per-file-ignores]\n"**/tests/*" = ["S101"]\n\n'
        + pyproject.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    monkeypatch.chdir(root)

    apply()

    document = _toml(pyproject)
    assert "project" not in document
    assert not {"pyright", "ruff"} & set(document.get("tool", {}))


def test_pin_ruff_target_leaves_a_no_package_root_alone(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.NODE_LIB)
    path = root / "pyproject.toml"
    path.write_text(_BARE, encoding="utf-8")
    before = path.read_bytes()

    assert pin_ruff_target(root, config) is False
    assert path.read_bytes() == before


def test_reconcile_writes_the_groups_it_is_given(tmp_path: Path) -> None:
    root, config = _root(tmp_path, ArchetypeName.PYTHON_WEB_APP)

    reconcile_pyproject(
        root, config, Path("pyproject.toml"), {"dev": ["only-this>=1"], "docs": []}
    )

    assert _toml(root / "pyproject.toml")["dependency-groups"]["dev"] == [
        "only-this>=1"
    ]
