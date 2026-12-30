"""`kiln new` for a python app or tool writes each internal package."""

from __future__ import annotations

import subprocess
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from rn_forge.commons.runtime.console import OutputMode, console
from rn_forge.kiln.commands.new import new
from rn_forge.kiln.constants import ArchetypeName
from tests.conftest import requires
from tests.modules.tasks.support import _run_task

LAYER = """\
[archetype.{archetype}]
packages = ["packages/core", "packages/render-engine"]
"""

ARCHETYPES = [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL]
NAMES = ["core", "render-engine"]


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`kiln new` stages beneath the current directory; keep that out of the repo."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _reset_console_mode() -> Iterator[None]:
    yield
    console.set_mode(OutputMode.PLAIN)


def _build(tmp_path: Path, archetype: ArchetypeName) -> Path:
    layer = tmp_path / "layer"
    layer.mkdir(parents=True, exist_ok=True)
    (layer / "config.toml").write_text(
        LAYER.format(archetype=archetype.value), encoding="utf-8"
    )
    directory = tmp_path / "demo"
    new(
        directory,
        archetype=archetype,
        config=str(layer),
        owner="rn-forge",
        yes=True,
    )
    return directory


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(params=ARCHETYPES)
def archetype(request: pytest.FixtureRequest) -> ArchetypeName:
    return request.param


@pytest.fixture
def built(tmp_path: Path, archetype: ArchetypeName) -> Path:
    return _build(tmp_path, archetype)


def test_new_writes_each_app_package_as_an_internal_member(built: Path) -> None:
    for name in NAMES:
        member = built / "packages" / name
        module = Path("src") / name.replace("-", "_")
        project = _toml(member / "pyproject.toml")["project"]
        assert project["name"] == name
        assert project["version"] == "0.0.0"
        assert not project.get("dependencies")
        assert "scripts" not in project
        assert "urls" not in project
        assert (member / module / "__init__.py").is_file()
        assert (member / module / "py.typed").is_file()
        assert (member / "tests" / "test_package.py").is_file()
        for absent in ("README.md", "CHANGELOG.md", "docs", "mkdocs.yml"):
            assert not (member / absent).exists()


def test_the_root_depends_on_each_package(built: Path) -> None:
    root = _toml(built / "pyproject.toml")
    uv = root["tool"]["uv"]
    assert uv["workspace"]["members"] == [f"packages/{n}" for n in NAMES]
    assert set(NAMES) <= set(root["project"]["dependencies"])
    assert uv["sources"] == {n: {"workspace": True} for n in NAMES}
    assert root["project"]["scripts"]
    assert uv["no-sources"] is True


def _tools() -> tuple[str, str]:
    """The overrides a rendered repository needs: its pinned kiln ref is unreachable."""
    bin_dir = Path(sys.executable).parent
    return f"KILN={bin_dir / 'kiln'}", f"DEVOPS={bin_dir / 'kiln-devops'}"


def _commit(repo: Path) -> None:
    for args in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", *args], cwd=repo, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"],
        cwd=repo,
        check=True,
    )


@pytest.fixture
def gated(built: Path) -> Path:
    _commit(built)
    done = _run_task(built, "setup")
    assert done.returncode == 0, done.stderr
    return built


@requires("task")
@pytest.mark.network
@pytest.mark.slow
def test_new_app_with_packages_passes_the_gate(gated: Path) -> None:
    for args in (
        ("validate", *_tools()),
        ("lint", "KILN_DOCTOR_FULL=1", *_tools()),
    ):
        done = _run_task(gated, *args)
        assert done.returncode == 0, done.stderr
    done = _run_task(gated, "version", *_tools(), "--", "patch")
    assert done.returncode == 0, done.stderr
    assert _toml(gated / "pyproject.toml")["project"]["version"] == "0.1.1"
    for name in NAMES:
        project = _toml(gated / "packages" / name / "pyproject.toml")["project"]
        assert project["version"] == "0.0.0"


@requires("task")
@pytest.mark.network
@pytest.mark.slow
def test_an_app_package_fault_fails_the_gate(gated: Path) -> None:
    root_module = _toml(gated / "pyproject.toml")["project"]["name"].replace("-", "_")
    init = gated / "packages/core/src/core/__init__.py"
    failing = gated / "packages/core/tests/test_fail.py"
    cases = (
        ("lint", init, "import os\n"),
        ("typecheck", init, 'x: int = "s"\n'),
        ("test", failing, "def test_x():\n    assert False\n"),
        ("lint", init, f"import {root_module}\n"),
    )
    for verb, path, text in cases:
        original = path.read_text(encoding="utf-8") if path.exists() else None
        try:
            path.write_text((original or "") + text, encoding="utf-8")
            done = _run_task(gated, verb, *_tools())
            assert done.returncode != 0, done.stdout
        finally:
            if original is None:
                path.unlink()
            else:
                path.write_text(original, encoding="utf-8")
    done = _run_task(gated, "test:coverage", *_tools())
    assert done.returncode == 0, done.stdout + done.stderr
    coverage = (gated / "coverage.xml").read_text(encoding="utf-8")
    assert "packages/core/src/" in coverage


@requires("task")
@pytest.mark.network
@pytest.mark.slow
def test_a_tool_with_a_package_installs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built = _build(tmp_path, ArchetypeName.PYTHON_TOOL)
    _commit(built)
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(built), str(clone)], check=True)
    tools, bins = tmp_path / "tools", tmp_path / "bins"
    monkeypatch.setenv("UV_TOOL_DIR", str(tools))
    monkeypatch.setenv("UV_TOOL_BIN_DIR", str(bins))
    done = subprocess.run(
        ["uv", "tool", "install", str(clone)], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    name = _toml(built / "pyproject.toml")["project"]["name"]
    imported = subprocess.run(
        [str(tools / name / "bin/python"), "-c", "import core"], capture_output=True
    )
    assert imported.returncode == 0
    helped = subprocess.run([str(bins / name), "--help"], capture_output=True)
    assert helped.returncode == 0
