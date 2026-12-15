"""Tests for rn_forge.kiln.migrations.flat_archetype."""

from __future__ import annotations

import copy
import shutil
import tomllib
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import write_config

from rn_forge.kiln import commands
from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH
from rn_forge.kiln.migrations import flat_archetype
from rn_forge.kiln.modules.core.config import catalog
from rn_forge.kiln.modules.core.config.manager import ConfigManager

FIXTURES = Path(__file__).parent.parent / "fixtures" / "migrations" / "sparse_config"


def test_the_named_table_is_lifted() -> None:
    document = {
        "repository": {"archetype": ArchetypeName.PYTHON_LIB},
        "archetype": {ArchetypeName.PYTHON_LIB: {"packages": ["packages/a"]}},
    }

    assert flat_archetype.convert(document)["archetype"] == {"packages": ["packages/a"]}


def test_a_flat_table_is_unchanged() -> None:
    document: dict[str, Any] = {
        "repository": {"archetype": ArchetypeName.PYTHON_LIB},
        "archetype": {"packages": []},
    }
    before = copy.deepcopy(document)

    assert flat_archetype.convert(document) == document
    assert document == before


def test_a_table_for_another_archetype_is_left_in_place() -> None:
    document = {
        "repository": {"archetype": ArchetypeName.PYTHON_LIB},
        "archetype": {ArchetypeName.PYTHON_APP: {"module": "x"}},
    }

    assert flat_archetype.convert(document) == document


def test_apply_writes_an_old_config_flat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write_config(tmp_path, ArchetypeName.PYTHON_TOOL, name="demo")
    config = root / CONFIG_PATH
    config.write_text(
        config.read_text(encoding="utf-8")
        + '\n[archetype.python-tool]\nmodule = "example.tool"\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(root)

    commands.apply(force_all=True)

    written = tomllib.loads(config.read_text(encoding="utf-8"))
    assert written["archetype"] == {"module": "example.tool"}
    first = config.read_text(encoding="utf-8")
    commands.apply(force_all=True)
    assert config.read_text(encoding="utf-8") == first


@pytest.mark.parametrize("repo", ["pykit", "apollo", "agentkit"])
def test_the_adopter_configs_load_flat(repo: str, tmp_path: Path) -> None:
    target = tmp_path / ".rn-forge" / "kiln"
    target.mkdir(parents=True)
    shutil.copy(FIXTURES / repo / "config.toml", target / "config.toml")

    config = ConfigManager().load(tmp_path, allow_schema_upgrade=True)

    text = catalog.render(config, header="")
    assert "[archetype]" in text
    assert "[archetype.python-" not in text
