"""The architecture records' catalogue."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import LIB_PACKAGES, write_config

from rn_forge.kiln.modules.core.architecture import RECORDS, records_for
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

CLI = '\n[cli]\nname = "demo"\n\n[[cli.commands]]\nname = "hello"\ntarget = "demo.commands.hello:hello"\n'


def _ids(
    tmp_path: Path,
    archetype: str,
    backend: str | None = None,
    frontend: str | None = None,
    tail: str = "",
) -> list[str]:
    root = write_config(
        tmp_path,
        archetype,
        backend=backend,
        frontend=frontend,
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
        tail=tail,
    )
    return [record.id for record in records_for(load_config(root))]


@pytest.mark.parametrize(
    ("archetype", "expected"),
    [
        (ArchetypeName.PYTHON_APP, ["ARCH-0001", "ARCH-0002"]),
        (ArchetypeName.PYTHON_TOOL, ["ARCH-0001", "ARCH-0002"]),
        (ArchetypeName.PYTHON_LIB, ["ARCH-0003"]),
        (ArchetypeName.NODE_LIB, []),
    ],
)
def test_each_cell_gets_its_records(
    tmp_path: Path, archetype: str, expected: list[str]
) -> None:
    assert _ids(tmp_path, archetype) == expected


@pytest.mark.parametrize(
    ("archetype", "backend", "frontend", "expected"),
    [
        (
            ArchetypeName.PYTHON_WEB_API,
            "fastapi",
            None,
            ["ARCH-0001", "ARCH-0002", "ARCH-0004"],
        ),
        (
            ArchetypeName.PYTHON_WEB_APP,
            "fastapi",
            "angular",
            ["ARCH-0001", "ARCH-0002", "ARCH-0004", "ARCH-0005"],
        ),
        (ArchetypeName.PYTHON_WEB_API, "django", None, ["ARCH-0001", "ARCH-0002"]),
    ],
)
def test_each_web_cell_gets_its_records(
    tmp_path: Path,
    archetype: str,
    backend: str,
    frontend: str | None,
    expected: list[str],
) -> None:
    assert _ids(tmp_path, archetype, backend, frontend) == expected


def test_record_ids_are_unique_and_in_order() -> None:
    ids = [record.id for record in RECORDS]
    assert ids == sorted(set(ids))
    assert ids == [
        "ARCH-0001",
        "ARCH-0002",
        "ARCH-0003",
        "ARCH-0004",
        "ARCH-0005",
        "ARCH-0006",
    ]


@pytest.mark.parametrize(
    ("archetype", "backend", "expected"),
    [
        (ArchetypeName.PYTHON_APP, None, ["ARCH-0001", "ARCH-0002", "ARCH-0006"]),
        (ArchetypeName.PYTHON_TOOL, None, ["ARCH-0001", "ARCH-0002", "ARCH-0006"]),
        (
            ArchetypeName.PYTHON_WEB_API,
            "fastapi",
            ["ARCH-0001", "ARCH-0002", "ARCH-0004", "ARCH-0006"],
        ),
    ],
)
def test_a_command_line_adds_the_commands_record(
    tmp_path: Path, archetype: str, backend: str | None, expected: list[str]
) -> None:
    assert _ids(tmp_path, archetype, backend, tail=CLI) == expected


def test_a_library_with_a_command_line_gets_no_commands_record(
    tmp_path: Path,
) -> None:
    assert _ids(tmp_path, ArchetypeName.PYTHON_LIB, tail=CLI) == ["ARCH-0003"]
