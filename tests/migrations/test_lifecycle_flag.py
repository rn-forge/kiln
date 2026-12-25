"""Tests for rn_forge.kiln.migrations.lifecycle_flag."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.commons.exceptions import AppException
from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH
from rn_forge.kiln.migrations import lifecycle_flag
from rn_forge.kiln.composition.manager import load as load_config

HEAD = """
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "{archetype}"
{lifecycle}
"""


def _write(root: Path, archetype: str, lifecycle: str, tail: str = "") -> Path:
    path = root / CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        HEAD.format(archetype=archetype, lifecycle=lifecycle) + tail, encoding="utf-8"
    )
    return root


def test_python_app_with_lifecycle_becomes_python_tool(tmp_path: Path) -> None:
    root = _write(
        tmp_path,
        ArchetypeName.PYTHON_APP,
        "lifecycle = true",
        '\n[archetype]\nmodule = "x.y"\n',
    )

    config = load_config(root)

    assert config.archetype == ArchetypeName.PYTHON_TOOL
    assert config.lifecycle is True
    assert config.document.archetype.module == "x.y"
    assert "lifecycle" not in type(config.document.repository).model_fields


def test_an_old_named_table_moves_with_it(tmp_path: Path) -> None:
    root = _write(
        tmp_path,
        ArchetypeName.PYTHON_APP,
        "lifecycle = true",
        '\n[archetype.python-app]\nmodule = "x.y"\n',
    )

    config = load_config(root)

    assert config.archetype == ArchetypeName.PYTHON_TOOL
    assert config.document.archetype.module == "x.y"


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_LIB, ArchetypeName.PYTHON_TOOL],
)
def test_lifecycle_false_is_dropped(archetype: str) -> None:
    converted = lifecycle_flag.convert(
        {"repository": {"archetype": archetype, "lifecycle": False}}
    )

    assert converted == {"repository": {"archetype": archetype}}


def test_lifecycle_true_elsewhere_is_refused(tmp_path: Path) -> None:
    root = _write(tmp_path, ArchetypeName.PYTHON_LIB, "lifecycle = true")

    with pytest.raises(AppException, match=r"repository\.lifecycle"):
        load_config(root)
