"""A migration is reached only through `runner.run` and `conversions.convert`."""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "rn_forge.kiln.migrations"
PACKAGE_DIR = Path("src/rn_forge/kiln/migrations")
TESTS_DIR = Path("tests/migrations")
SHARED_TESTS = {"test_migrations.py", "support.py"}
PUBLIC = {"base", "conversions", "runner"}
"""The package's modules that are not migrations and may be imported from outside."""


def _modules(root: Path) -> set[str]:
    return {
        path.stem
        for path in (root / PACKAGE_DIR).glob("*.py")
        if path.stem not in PUBLIC | {"__init__", "relocate"}
    }


def _imported(path: Path) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        targets: list[str] = []
        if isinstance(node, ast.Import):
            targets = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            targets = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
        for target in targets:
            if target.startswith(f"{PACKAGE}."):
                part = target[len(PACKAGE) + 1 :].split(".")[0]
                found.append((node.lineno, part))
    return sorted(set(found))


def _violations(files: Iterable[Path], *, root: Path = ROOT) -> list[str]:
    modules = _modules(root)
    lines: set[str] = set()
    for path in files:
        relative = path.relative_to(root)
        if relative.parent == PACKAGE_DIR:
            if relative.stem in modules:
                banned = modules - {relative.stem}
            else:
                continue
        elif relative.parent == TESTS_DIR:
            if relative.name in SHARED_TESTS:
                continue
            banned = modules - {relative.stem.removeprefix("test_")}
        else:
            banned = modules
        lines.update(
            f"{relative.as_posix()}:{line}: {PACKAGE}.{part}"
            for line, part in _imported(path)
            if part in banned
        )
    return sorted(lines)


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _layout(root: Path) -> None:
    for module in ("a", "b", "base", "epic_ranges"):
        _write(root, f"{PACKAGE_DIR}/{module}.py", "")


def _real(*folders: str) -> list[Path]:
    return [p for folder in folders for p in sorted((ROOT / folder).rglob("*.py"))]


def test_an_outside_import_of_a_migration_module_is_reported(tmp_path: Path) -> None:
    _layout(tmp_path)
    files = [
        _write(
            tmp_path,
            "src/rn_forge/kiln/commands/x.py",
            f"from {PACKAGE} import epic_ranges\n",
        ),
        _write(tmp_path, "scripts/y.py", f"import {PACKAGE}.a\n"),
    ]
    assert _violations(files, root=tmp_path) == [
        f"scripts/y.py:1: {PACKAGE}.a",
        f"src/rn_forge/kiln/commands/x.py:1: {PACKAGE}.epic_ranges",
    ]


def test_the_package_and_its_public_modules_may_be_imported(tmp_path: Path) -> None:
    _layout(tmp_path)
    path = _write(
        tmp_path,
        "src/rn_forge/kiln/commands/x.py",
        f"from {PACKAGE} import runner\n"
        f"from {PACKAGE}.base import Migrated\n"
        f"from {PACKAGE}.conversions import convert\n",
    )
    assert _violations([path], root=tmp_path) == []


def test_a_migration_importing_another_is_reported(tmp_path: Path) -> None:
    _layout(tmp_path)
    bad = _write(tmp_path, f"{PACKAGE_DIR}/a.py", f"from {PACKAGE} import b\n")
    good = _write(tmp_path, f"{PACKAGE_DIR}/b.py", f"from {PACKAGE}.base import X\n")
    assert _violations([bad, good], root=tmp_path) == [
        f"{PACKAGE_DIR.as_posix()}/a.py:1: {PACKAGE}.b"
    ]


def test_a_migration_test_importing_another_migration_is_reported(
    tmp_path: Path,
) -> None:
    _layout(tmp_path)
    bad = _write(tmp_path, "tests/migrations/test_a.py", f"from {PACKAGE} import b\n")
    good = _write(tmp_path, "tests/migrations/test_b.py", f"from {PACKAGE} import b\n")
    assert _violations([bad, good], root=tmp_path) == [
        f"tests/migrations/test_a.py:1: {PACKAGE}.b"
    ]


def test_no_file_outside_the_package_imports_a_migration_module() -> None:
    files = [
        p
        for p in _real("src", "scripts", "tests")
        if not p.relative_to(ROOT).is_relative_to(PACKAGE_DIR)
        and not p.relative_to(ROOT).is_relative_to(TESTS_DIR)
    ]
    assert _violations(files) == []


def test_no_migration_imports_another() -> None:
    assert _violations(_real(PACKAGE_DIR.as_posix())) == []


def test_each_migration_test_imports_only_its_own_migration() -> None:
    assert _violations(_real(TESTS_DIR.as_posix())) == []
