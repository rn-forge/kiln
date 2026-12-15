"""Python's `task version`, run in a temporary git repository.

The rendered cell is copied into a repository, and `uv` and `uvx` are fakes on
`PATH` that log their arguments, so no test reaches a real package index.
"""

from __future__ import annotations

from rn_forge.kiln.config import api_package

import os
import shutil
import stat
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from tests.conftest import LIB_PACKAGES, git, requires, write_config

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.core import cycle

pytestmark = requires("task", "git", "bash")

Run = Callable[..., subprocess.CompletedProcess[str]]

VERSION = "1.3.0"
NOTES = "echo notes"


def _render(root: Path, archetype: str, **config: object) -> Path:
    write_config(root, archetype, name="demo", docs="mkdocs", **config)  # type: ignore[arg-type]
    cycle.apply(root)
    shutil.rmtree(root / "home", ignore_errors=True)
    return root


@pytest.fixture(scope="module")
def tool_cell(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _render(tmp_path_factory.mktemp("tool"), "python-tool")


@pytest.fixture(scope="module")
def lib_cell(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _render(
        tmp_path_factory.mktemp("lib"),
        "python-lib",
        packages=["packages/golden-alpha", "packages/golden-beta"],
    )


@pytest.fixture(scope="module")
def web_cell(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _render(tmp_path_factory.mktemp("web"), "python-web-api", backend="fastapi")


def _stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _runner(cell: Path, tmp_path: Path, changelog: str | None) -> Run:
    """Run `task <args>` in a copy of `cell`; `changelog` is the file to create."""
    work = tmp_path / "work"
    shutil.copytree(cell, work)
    git(work, "init", "-q", "-b", "main")
    if changelog is not None:
        path = work / changelog
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Changelog\n\n## [Unreleased]\n\n- x\n", encoding="utf-8")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "c")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.log"

    def go(*args: str, devops: str = NOTES) -> subprocess.CompletedProcess[str]:
        _stub(
            bin_dir,
            "uv",
            f'echo "uv $*" >> "{log}"\n'
            f'case "$*" in *"--short"*) echo {VERSION} ;; *) cat > /dev/null ;; esac',
        )
        # `uvx` is `{{.DEVOPS}}`: the notes and changelog commands are faked.
        _stub(bin_dir, "uvx", f'echo "uvx $*" >> "{log}"; {devops}')
        return subprocess.run(
            ["task", *args],
            cwd=work,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
        )

    return go


def _calls(tmp_path: Path) -> list[str]:
    log = tmp_path / "calls.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def _kinds(calls: list[str]) -> list[str]:
    """Each call reduced to its tool and verb, mdformat batches collapsed."""
    out: list[str] = []
    for call in calls:
        kind = "mdformat" if "mdformat" in call else " ".join(call.split()[:3])
        if kind not in out[-1:]:
            out.append(kind)
    return out


def test_version_prints_with_no_argument(tool_cell: Path, tmp_path: Path) -> None:
    result = _runner(tool_cell, tmp_path, "CHANGELOG.md")("version")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == VERSION
    assert _calls(tmp_path) == ["uv version --short"]


def test_a_bump_stamps_the_changelog_then_formats(
    tool_cell: Path, tmp_path: Path
) -> None:
    result = _runner(tool_cell, tmp_path, "CHANGELOG.md")("version", "--", "minor")
    assert result.returncode == 0, result.stderr
    calls = _calls(tmp_path)
    assert calls[0].startswith("uvx ") and " notes CHANGELOG.md Unreleased" in calls[0]
    assert calls[1:3] == ["uv version --bump minor", "uv version --short"]
    assert calls[3].startswith("uvx ")
    assert f" changelog CHANGELOG.md {VERSION}" in calls[3]
    assert all("mdformat" in c for c in calls[4:]) and len(calls) > 4


def test_a_bump_stops_when_the_notes_are_missing(
    tool_cell: Path, tmp_path: Path
) -> None:
    result = _runner(tool_cell, tmp_path, "CHANGELOG.md")(
        "version", "--", "minor", devops="exit 1"
    )
    assert result.returncode != 0
    assert not any(c.startswith("uv version --bump") for c in _calls(tmp_path))


def test_an_exact_version_is_passed_through(tool_cell: Path, tmp_path: Path) -> None:
    result = _runner(tool_cell, tmp_path, "CHANGELOG.md")("version", "--", "1.3.0")
    assert result.returncode == 0, result.stderr
    assert "uv version 1.3.0" in _calls(tmp_path)


def test_an_unknown_bump_is_refused(tool_cell: Path, tmp_path: Path) -> None:
    result = _runner(tool_cell, tmp_path, "CHANGELOG.md")("version", "--", "bogus")
    assert result.returncode != 0
    assert "::error::pass patch, minor, major or x.y.z" in result.stderr
    assert not any(c.startswith("uv version") for c in _calls(tmp_path))


def test_a_bump_without_a_changelog_still_bumps(
    tool_cell: Path, tmp_path: Path
) -> None:
    result = _runner(tool_cell, tmp_path, None)("version", "--", "patch")
    assert result.returncode == 0, result.stderr
    calls = _calls(tmp_path)
    assert calls[:2] == ["uv version --bump patch", "uv version --short"]
    assert not any(" notes " in c or " changelog " in c for c in calls)


def test_a_workspace_bump_takes_a_package(lib_cell: Path, tmp_path: Path) -> None:
    changelog = "packages/golden-alpha/CHANGELOG.md"
    result = _runner(lib_cell, tmp_path, changelog)(
        "version", "--", "minor", "golden-alpha"
    )
    assert result.returncode == 0, result.stderr
    calls = _calls(tmp_path)
    assert f" notes {changelog} Unreleased" in calls[0]
    assert calls[1:3] == [
        "uv version --bump minor --package golden-alpha",
        "uv version --short --package golden-alpha",
    ]
    assert f" changelog {changelog} {VERSION}" in calls[3]


def test_a_workspace_with_one_argument_still_prints_that_package(
    lib_cell: Path, tmp_path: Path
) -> None:
    result = _runner(lib_cell, tmp_path, None)("version", "--", "golden-alpha")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == VERSION
    assert _calls(tmp_path) == ["uv version --short --package golden-alpha"]


def test_a_workspace_refuses_an_unknown_package(lib_cell: Path, tmp_path: Path) -> None:
    result = _runner(lib_cell, tmp_path, None)("version", "--", "minor", "nope")
    assert result.returncode != 0
    assert "::error::nope is not a package" in result.stderr
    assert _calls(tmp_path) == []


def test_a_web_bump_uses_the_api_package(web_cell: Path, tmp_path: Path) -> None:
    config = KilnConfig.load(web_cell)
    changelog = f"{config.settings.api_dir}/CHANGELOG.md"
    result = _runner(web_cell, tmp_path, changelog)("version", "--", "minor")
    assert result.returncode == 0, result.stderr
    calls = _calls(tmp_path)
    assert f" notes {changelog} Unreleased" in calls[0]
    assert calls[1:3] == [
        f"uv version --bump minor --package {api_package(config)}",
        f"uv version --short --package {api_package(config)}",
    ]
    assert f" changelog {changelog} {VERSION}" in calls[3]
