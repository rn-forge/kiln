"""`reuses_coverage`: when the legs' coverage can stand in for a second run."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.core.coverage import reuses_coverage, reuses_node_coverage
from tests.conftest import LIB_PACKAGES, write_config
from rn_forge.kiln.composition.manager import load as load_config

PYTHON = [
    ArchetypeName.PYTHON_LIB,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
]


def _config(root: Path, archetype: str, override: str | None = None) -> KilnConfig:
    tail = (
        ""
        if override is None
        else f'\n[tasks]\n[tasks.command_overrides]\n"{override}" = "echo hi"\n'
    )
    write_config(
        root,
        archetype,
        name="demo",
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
        frontend="angular" if archetype == ArchetypeName.PYTHON_WEB_APP else None,
        backend="fastapi"
        if archetype in (ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP)
        else None,
        release="nx-dispatch" if archetype == ArchetypeName.NODE_LIB else None,
        sonar=False if archetype == ArchetypeName.DOCS_SITE else None,
        tail=tail,
    )
    return load_config(root)


@pytest.mark.parametrize("archetype", PYTHON)
def test_python_archetypes_reuse_coverage(tmp_path: Path, archetype: str) -> None:
    assert reuses_coverage(_config(tmp_path, archetype)) is True


@pytest.mark.parametrize("archetype", [ArchetypeName.NODE_LIB, ArchetypeName.DOCS_SITE])
def test_other_archetypes_do_not(tmp_path: Path, archetype: str) -> None:
    assert reuses_coverage(_config(tmp_path, archetype)) is False


@pytest.mark.parametrize("key", ["python:test", "python:test:coverage"])
def test_a_test_override_turns_it_off(tmp_path: Path, key: str) -> None:
    assert reuses_coverage(_config(tmp_path, ArchetypeName.PYTHON_TOOL, key)) is False


def test_an_unrelated_override_does_not(tmp_path: Path) -> None:
    config = _config(tmp_path, ArchetypeName.PYTHON_TOOL, "python:lint")
    assert reuses_coverage(config) is True


def test_reuses_node_coverage(tmp_path: Path) -> None:
    assert reuses_node_coverage(_config(tmp_path / "a", ArchetypeName.NODE_LIB))
    assert not reuses_node_coverage(
        _config(tmp_path / "b", ArchetypeName.NODE_LIB, "node:test")
    )
    assert reuses_node_coverage(
        _config(tmp_path / "c", ArchetypeName.NODE_LIB, "node:build")
    )
    for archetype in (*PYTHON, ArchetypeName.DOCS_SITE):
        assert not reuses_node_coverage(_config(tmp_path / archetype, archetype))
