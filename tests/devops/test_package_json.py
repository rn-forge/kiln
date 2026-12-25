"""`package_json`: the one reader of a `package.json` and its dependency fields."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rn_forge.kiln.devops import package_json


def test_read_returns_the_object(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(json.dumps({"name": "a"}), encoding="utf-8")
    assert package_json.read(tmp_path) == {"name": "a"}


def test_read_refuses_non_object_json(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        package_json.read(tmp_path)


def test_read_raises_oserror_when_missing(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        package_json.read(tmp_path)


def test_dependency_fields_are_the_published_ones() -> None:
    assert package_json.DEPENDENCY_FIELDS == (
        "dependencies",
        "peerDependencies",
        "optionalDependencies",
    )
