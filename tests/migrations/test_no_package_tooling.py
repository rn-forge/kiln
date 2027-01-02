"""Tests for rn_forge.kiln.migrations.no_package_tooling."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import write_config

from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.migrations import no_package_tooling
from rn_forge.kiln.migrations.base import Context, Migrated
from rn_forge.kiln.composition.manager import load as load_config

OLD = """# root tooling
[project]
name = "sample"
version = "0.1.0"
requires-python = ">=3.14"
dependencies = []

[tool.pyright]
reportMissingTypeStubs = false
typeCheckingMode = "strict"
venv = ".venv"
venvPath = "."

[tool.pytest.ini_options]
addopts = "-ra --import-mode=importlib -n auto"

[tool.ruff.lint.per-file-ignores]
"**/tests/*" = ["ANN", "D", "PLR2004", "S101", "TID251"]

[tool.uv]
no-sources = true # keep

[dependency-groups]
dev = [
    "actionlint-py>=1.7",
    "google-yamlfmt>=0.21.0",
    "import-linter>=2.15",
    "pip-audit>=2.10",
    "pip-licenses>=5",
    "pyright>=1.1",
    "pytest>=9.1",
    "pytest-cov>=7.1",
    "pytest-xdist>=3.8",
    "ruff>=0.16",
    "taplo>=0.9",
    "zizmor>=1.31",
]
docs = [
    "mdformat>=1.0.0",
    "mdformat-front-matters>=2.0.0",
    "mdformat-gfm>=0.4",
    "mdformat-mkdocs>=5.3.0",
    "mkdocs-material>=9.6",
    "mkdocstrings[python]>=0.30",
]
"""

REMOVED_DEV = {
    "import-linter",
    "pip-audit",
    "pip-licenses",
    "pyright",
    "pytest",
    "pytest-cov",
    "pytest-xdist",
    "ruff",
}
PYPROJECT = Path("pyproject.toml")


def _context(
    tmp_path: Path, archetype: str = ArchetypeName.DOCS_SITE, *, dry_run: bool = False
) -> Context:
    root = write_config(tmp_path, archetype, sonar=False)
    return Context(root, load_config(root), tmp_path / "home", dry_run)


def _name(entry: str) -> str:
    return entry.split(">")[0].split("[")[0].split("=")[0]


def _expected(text: str) -> dict[str, Any]:
    parsed = tomllib.loads(text)
    for table in ("pyright", "pytest", "ruff"):
        parsed.get("tool", {}).pop(table, None)
    groups = parsed["dependency-groups"]
    groups["dev"] = [e for e in groups["dev"] if _name(e) not in REMOVED_DEV]
    groups["docs"] = [e for e in groups["docs"] if _name(e) != "mkdocstrings"]
    return parsed


def _assert_old_minus_removals(text: str) -> None:
    assert tomllib.loads(text) == _expected(OLD)
    assert OLD[: OLD.index("dependencies = []") + len("dependencies = []")] in text
    assert "no-sources = true # keep" in text
    assert "\n\n\n" not in text


def test_removes_the_stale_tooling_from_a_pre_tooling_root(tmp_path: Path) -> None:
    context = _context(tmp_path)
    (context.root / PYPROJECT).write_text(OLD, encoding="utf-8")

    result = no_package_tooling.migrate(context)

    assert result.written == frozenset({PYPROJECT})
    _assert_old_minus_removals((context.root / PYPROJECT).read_text(encoding="utf-8"))


@pytest.mark.parametrize("coverage", [False, True])
def test_keeps_other_entries_and_formatting(tmp_path: Path, coverage: bool) -> None:
    context = _context(tmp_path)
    old = OLD + ("\n[tool.coverage.run]\nbranch = true\n" if coverage else "")
    (context.root / PYPROJECT).write_text(old, encoding="utf-8")

    no_package_tooling.migrate(context)

    text = (context.root / PYPROJECT).read_text(encoding="utf-8")
    for kept in (
        "actionlint-py",
        "google-yamlfmt",
        "taplo",
        "zizmor",
        "mdformat-gfm",
        "mkdocs-material",
        "[tool.uv]",
        "# keep",
    ):
        assert kept in text
    assert ("[tool.coverage.run]" in text) is coverage


def test_a_current_file_is_not_written(tmp_path: Path) -> None:
    context = _context(tmp_path)
    path = context.root / PYPROJECT
    path.write_text(OLD, encoding="utf-8")
    no_package_tooling.migrate(context)
    before = (path.read_bytes(), path.stat().st_mtime_ns)

    result = no_package_tooling.migrate(context)

    assert result == Migrated()
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before


def test_a_python_archetype_is_not_written(tmp_path: Path) -> None:
    context = _context(tmp_path, ArchetypeName.PYTHON_TOOL)
    path = context.root / PYPROJECT
    path.write_text(OLD, encoding="utf-8")

    assert no_package_tooling.migrate(context) == Migrated()
    assert path.read_text(encoding="utf-8") == OLD


def test_dry_run_reports_and_writes_nothing(tmp_path: Path) -> None:
    context = _context(tmp_path, dry_run=True)
    path = context.root / PYPROJECT
    path.write_text(OLD, encoding="utf-8")

    result = no_package_tooling.migrate(context)

    assert result.written == frozenset({PYPROJECT})
    assert path.read_text(encoding="utf-8") == OLD


def test_a_missing_file_does_nothing(tmp_path: Path) -> None:
    assert no_package_tooling.migrate(_context(tmp_path)) == Migrated()


def test_matches_by_distribution_name_not_by_floor(tmp_path: Path) -> None:
    context = _context(tmp_path)
    path = context.root / PYPROJECT
    path.write_text(
        """[project]
name = "sample"

[dependency-groups]
dev = ["ruff>=0.1", "pytest-cov>=0", "ruff-lsp>=1", "taplo>=0.9"]
docs = ["mkdocstrings>=0.1", "mkdocs-material>=9.6"]
""",
        encoding="utf-8",
    )

    no_package_tooling.migrate(context)

    groups = tomllib.loads(path.read_text(encoding="utf-8"))["dependency-groups"]
    assert groups["dev"] == ["ruff-lsp>=1", "taplo>=0.9"]
    assert groups["docs"] == ["mkdocs-material>=9.6"]
