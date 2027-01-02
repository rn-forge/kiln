"""Doctor reports a `pyproject.toml` whose TID251 keys differ from the map."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from rn_forge.commons.findings import Finding
from tests.conftest import run_check

from rn_forge.kiln import checks
from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.modules.python import replacements
from rn_forge.kiln.modules.python.checks import banned_api
from rn_forge.kiln.modules.python.replacements import Replacement
from rn_forge.kiln.constants import ArchetypeName

RMTREE = Replacement(
    "shutil.rmtree",
    "rn_forge.commons.fs.paths.PathUtils.delete",
    "0.11.0",
    None,
    "rn-forge-commons",
)
FLOOR = re.compile(r"rn-forge-commons>=[0-9.]+")


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, rendered_copy: Callable[..., Path]) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    monkeypatch.chdir(root)
    monkeypatch.setattr(replacements, "load_map", lambda: (RMTREE,))
    return root


def _floor(root: Path, version: str) -> None:
    path = root / "pyproject.toml"
    path.write_text(
        FLOOR.sub(f"rn-forge-commons>={version}", path.read_text(encoding="utf-8")),
        encoding="utf-8",
    )


def _check(root: Path) -> list[Finding]:
    return run_check(banned_api.NAME, root)


def test_fresh_bans_report_nothing(repo: Path) -> None:
    _floor(repo, "0.11.0")
    apply()
    assert _check(repo) == []


def test_a_raised_floor_is_stale(repo: Path) -> None:
    apply()
    assert _check(repo) == []
    _floor(repo, "0.11.0")
    (finding,) = _check(repo)
    assert finding.code == "banned-api.stale"
    assert "pyproject.toml" in finding.message
    assert "task kiln:apply" in finding.message


def test_a_hand_edited_ban_is_stale(repo: Path) -> None:
    _floor(repo, "0.11.0")
    apply()
    path = repo / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        "\n".join(line for line in text.splitlines() if "shutil.rmtree" not in line)
        + "\n",
        encoding="utf-8",
    )
    assert [f.code for f in _check(repo)] == ["banned-api.stale"]


def test_the_check_writes_nothing(repo: Path) -> None:
    _floor(repo, "0.11.0")
    before = (repo / "pyproject.toml").read_bytes()
    assert _check(repo)
    assert (repo / "pyproject.toml").read_bytes() == before


def test_the_check_is_registered_as_an_ownership_check() -> None:
    (check,) = (c for c in checks.CHECKS if c.name == banned_api.NAME)
    assert check.scope == "ownership"
    assert checks.names().index(banned_api.NAME) == (
        checks.names().index("rn-forge-deps") + 1
    )
