"""Archetype names, umbrella paths and remote URLs are spelled once, in constants."""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

from rn_forge.kiln import archetypes
from rn_forge.kiln.constants import ArchetypeName

ROOT = Path(__file__).resolve().parents[2]
SRC = Path("src/rn_forge/kiln")
CONSTANTS = SRC / "constants.py"
EXEMPT = (SRC / "modules/docs/checks/site.py", "docs-site")
NAMES = {a.value for a in ArchetypeName}
FRAGMENTS = (
    ".rn-forge/kiln",
    "github.com/rn-forge/",
    "githubusercontent.com/rn-forge/",
)


def _literals(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def _violations(files: Iterable[Path], *, root: Path = ROOT) -> list[str]:
    lines: set[str] = set()
    for path in files:
        relative = path.relative_to(root)
        if relative == CONSTANTS or relative.is_relative_to(SRC / "devops"):
            continue
        for line, value in _literals(path):
            if relative == EXEMPT[0] and value == EXEMPT[1]:
                continue
            if value in NAMES or any(f in value for f in FRAGMENTS):
                lines.add(f"{relative.as_posix()}:{line}: {value}")
    return sorted(lines)


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_an_archetype_literal_is_reported(tmp_path: Path) -> None:
    path = _write(tmp_path, f"{SRC}/x.py", 'KIND = "python-lib"\n')
    assert _violations([path], root=tmp_path) == [f"{SRC}/x.py:1: python-lib"]


def test_an_archetype_name_inside_a_message_is_not_reported(tmp_path: Path) -> None:
    path = _write(tmp_path, f"{SRC}/x.py", 'MSG = "python-lib only, not {}"\n')
    assert _violations([path], root=tmp_path) == []


def test_a_docstring_is_not_reported(tmp_path: Path) -> None:
    path = _write(tmp_path, f"{SRC}/x.py", '"""python-lib at .rn-forge/kiln."""\n')
    assert _violations([path], root=tmp_path) == []


def test_an_umbrella_path_in_an_fstring_is_reported(tmp_path: Path) -> None:
    path = _write(tmp_path, f"{SRC}/x.py", 'X = f"see {1} .rn-forge/kiln/state.json"\n')
    assert _violations([path], root=tmp_path) == [
        f"{SRC}/x.py:1:  .rn-forge/kiln/state.json"
    ]


def test_a_remote_url_is_reported(tmp_path: Path) -> None:
    path = _write(tmp_path, f"{SRC}/x.py", 'U = "https://github.com/rn-forge/kiln"\n')
    assert _violations([path], root=tmp_path) == [
        f"{SRC}/x.py:1: https://github.com/rn-forge/kiln"
    ]


def test_the_check_name_exemption_holds_only_for_its_file(tmp_path: Path) -> None:
    exempt = _write(tmp_path, EXEMPT[0].as_posix(), 'NAME = "docs-site"\n')
    other = _write(tmp_path, f"{SRC}/x.py", 'NAME = "docs-site"\n')
    assert _violations([exempt, other], root=tmp_path) == [f"{SRC}/x.py:1: docs-site"]


def test_no_kiln_module_spells_a_constant_out() -> None:
    files = sorted((ROOT / SRC).rglob("*.py"))
    assert _violations(files) == []


def test_the_archetype_names_are_the_shipped_manifests() -> None:
    assert NAMES == set(archetypes.shipped())


def test_constants_imports_no_kiln_code() -> None:
    tree = ast.parse((ROOT / CONSTANTS).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert not any(a.name.startswith("rn_forge") for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            assert not (node.module or "").startswith("rn_forge")
