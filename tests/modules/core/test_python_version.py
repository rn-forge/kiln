"""What `.python-version` names, and what an apply would write there."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.modules.core import python_version, versions


@pytest.fixture(autouse=True)
def minimum(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(versions, "PYTHON_VERSION", "3.14")


def _read(root: Path, text: str) -> python_version.PythonVersion:
    (root / python_version.PATH).write_text(text, encoding="utf-8", newline="")
    return python_version.read(root)


@pytest.mark.parametrize(
    ("text", "current"),
    [
        ("3.13\n", "3.13"),
        ("3.13.9\n", "3.13.9"),
        ("3.9\n", "3.9"),
        ("3.13t\n", "3.13t"),
    ],
)
def test_an_older_version_is_raised_to_the_minimum(
    tmp_path: Path, text: str, current: str
) -> None:
    found = _read(tmp_path, text)

    assert found.current == current
    assert found.raised
    assert found.after == "3.14\n"


@pytest.mark.parametrize(
    "version", ["3.14", "3.14.2", "3.15", "3.15.0rc1", "3.15a2", "3.14t", "4.0"]
)
def test_a_version_at_or_above_the_minimum_is_kept(
    tmp_path: Path, version: str
) -> None:
    found = _read(tmp_path, f"{version}\n")

    assert found.readable
    assert not found.raised


def test_only_the_first_version_is_replaced(tmp_path: Path) -> None:
    found = _read(tmp_path, "# ours\n\n3.13  # old\n3.12\n")

    assert found.after == "# ours\n\n3.14  # old\n3.12\n"


def test_line_endings_are_kept(tmp_path: Path) -> None:
    found = _read(tmp_path, "# ours\r\n3.13\r\n")

    assert found.after == "# ours\r\n3.14\r\n"


def test_a_missing_file_gets_the_minimum(tmp_path: Path) -> None:
    found = python_version.read(tmp_path)

    assert found.readable
    assert found.raised
    assert found.current is None
    assert found.before == ""
    assert found.after == "3.14\n"


@pytest.mark.parametrize(
    "text", ["", "3\n", "pypy@3.11\n", "latest\n", "# only a comment\n"]
)
def test_an_unreadable_version_is_left_alone(tmp_path: Path, text: str) -> None:
    found = _read(tmp_path, text)

    assert not found.readable
    assert not found.raised
