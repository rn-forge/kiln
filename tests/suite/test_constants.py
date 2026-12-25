"""Archetype names, umbrella paths, remote URLs, the docs verbs and the config file
name are spelled once, in constants."""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

from rn_forge.kiln import archetypes
from rn_forge.kiln.constants import (
    BACKUPS,
    CONFIG_PATH,
    DOCS_VERBS,
    KILN_GIT,
    KILN_REPO,
    NGKIT_RAW,
    NGKIT_REPO,
    PYKIT_GIT,
    PYKIT_RAW,
    PYKIT_REPO,
    RENDERED,
    STATE_PATH,
    UMBRELLA,
    ArchetypeName,
)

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
TESTS = Path("tests")
TEST_EXEMPT = (
    (
        "tests/modules/docs/checks/test_site.py",
        "`docs-site` is the site check's name there, not the archetype",
    ),
    (
        "tests/test_archetypes.py",
        "asserts the shipped archetype names themselves",
    ),
)
TEST_EXEMPT_FILES = {path for path, _ in TEST_EXEMPT}
TEST_EQUAL = (
    NAMES
    | {p.as_posix() for p in (UMBRELLA, CONFIG_PATH, STATE_PATH, BACKUPS, RENDERED)}
    | {
        KILN_REPO,
        PYKIT_REPO,
        NGKIT_REPO,
        KILN_GIT,
        PYKIT_GIT,
        PYKIT_RAW,
        NGKIT_RAW,
    }
)


def _literals(path: Path, *, fstrings: bool = True) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    parts = (
        set()
        if fstrings
        else {
            id(part)
            for node in ast.walk(tree)
            if isinstance(node, ast.JoinedStr)
            for part in node.values
        }
    )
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
        and id(node) not in parts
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


def _test_violations(files: Iterable[Path], *, root: Path = ROOT) -> list[str]:
    lines: set[str] = set()
    for path in files:
        relative = path.relative_to(root).as_posix()
        if relative in TEST_EXEMPT_FILES or relative == "tests/suite/test_constants.py":
            continue
        for line, value in _literals(path, fstrings=False):
            if value in TEST_EQUAL:
                lines.add(f"{relative}:{line}: {value}")
    return sorted(lines)


def _test_files() -> list[Path]:
    skipped = (ROOT / TESTS / "fixtures", ROOT / TESTS / "devops/fixtures")
    return sorted(
        p
        for p in (ROOT / TESTS).rglob("*.py")
        if not any(p.is_relative_to(s) for s in skipped)
    )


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


def test_the_docs_verbs_string_is_built_from_the_constant() -> None:
    joined = " ".join(DOCS_VERBS)
    path = ROOT / SRC / "modules/instructions/artifacts.py"
    assert [value for _, value in _literals(path) if joined in value] == []


def test_only_migrations_spell_the_config_file_name() -> None:
    spelled = [
        f"{path.relative_to(ROOT).as_posix()}:{line}"
        for path in sorted((ROOT / SRC).rglob("*.py"))
        if path != ROOT / CONSTANTS
        and not path.is_relative_to(ROOT / SRC / "migrations")
        for line, value in _literals(path)
        if value == CONFIG_PATH.name
    ]
    assert spelled == []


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


def test_tests_spell_names_through_constants() -> None:
    assert _test_violations(_test_files()) == []


def test_the_test_rule_matches_equal_not_contained(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "tests/x.py",
        'A = "python-app"\nB = "python-app-x"\nC = "[project]\\nkind = \'python-app\'"\n',
    )
    assert _test_violations([path], root=tmp_path) == ["tests/x.py:1: python-app"]
