"""`kiln new` for a web archetype writes each internal package."""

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
from rn_forge.kiln.config import members
from rn_forge.kiln.constants import ArchetypeName
from tests.conftest import requires
from tests.modules.tasks.support import _run_task
from rn_forge.kiln.composition.manager import load as load_config

LAYER = """\
[archetype.python-web-api]
backend = "fastapi"
packages = ["packages/render-engine", "packages/compositor"]

[archetype.python-web-api.modules]
"packages/compositor" = "video.compositor"
"""


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`kiln new` stages beneath the current directory; keep that out of the repo."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _reset_console_mode() -> Iterator[None]:
    yield
    console.set_mode(OutputMode.PLAIN)


def _layer(directory: Path, body: str) -> str:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "config.toml").write_text(body, encoding="utf-8")
    return str(directory)


def _new(directory: Path, layer: str | None) -> None:
    new(
        directory,
        archetype=ArchetypeName.PYTHON_WEB_API,
        config=layer,
        owner="rn-forge",
        yes=True,
        allow_untested=True,
    )


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def built(tmp_path: Path) -> Path:
    _new(tmp_path / "demo", _layer(tmp_path / "layer", LAYER))
    return tmp_path / "demo"


def test_new_writes_each_package_as_an_internal_member(built: Path) -> None:
    modules = {
        "render-engine": Path("src/render_engine"),
        "compositor": Path("src/video/compositor"),
    }
    for name, module in modules.items():
        member = built / "packages" / name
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


def test_the_api_depends_on_each_package(built: Path) -> None:
    api = _toml(built / "apps/api/pyproject.toml")
    assert {"render-engine", "compositor"} <= set(api["project"]["dependencies"])
    assert api["tool"]["uv"]["sources"] == {
        "render-engine": {"workspace": True},
        "compositor": {"workspace": True},
    }
    expected = ["apps/api", "packages/render-engine", "packages/compositor"]
    root = _toml(built / "pyproject.toml")
    assert root["tool"]["uv"]["workspace"]["members"] == expected
    assert members(load_config(built)) == tuple(expected)


def test_the_api_member_is_unchanged_by_packages(built: Path, tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    _new(plain, None)
    with_packages = _toml(built / "apps/api/pyproject.toml")
    without = _toml(plain / "apps/api/pyproject.toml")
    assert "uvicorn" in " ".join(with_packages["dependency-groups"]["dev"])
    project = with_packages["project"]
    project["dependencies"] = [
        d for d in project["dependencies"] if d not in ("render-engine", "compositor")
    ]
    del with_packages["tool"]["uv"]["sources"]
    without["tool"]["uv"].pop("sources", None)
    # The two repositories differ in name, so compare past it.
    for document in (with_packages, without):
        document["project"].pop("name")
        document["tool"]["uv"]["build-backend"].pop("module-name")
    assert with_packages == without


def _tools() -> tuple[str, str]:
    """The overrides a rendered repository needs: its pinned kiln ref is unreachable."""
    bin_dir = Path(sys.executable).parent
    return f"KILN={bin_dir / 'kiln'}", f"DEVOPS={bin_dir / 'kiln-devops'}"


@pytest.fixture
def gated(built: Path) -> Path:
    for args in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", *args], cwd=built, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"],
        cwd=built,
        check=True,
    )
    done = _run_task(built, "setup")
    assert done.returncode == 0, done.stderr
    return built


@requires("task")
@pytest.mark.network
@pytest.mark.slow
def test_new_with_packages_passes_the_gate(gated: Path) -> None:
    for args in (
        ("validate", *_tools()),
        ("lint", "KILN_DOCTOR_FULL=1", *_tools()),
    ):
        done = _run_task(gated, *args)
        assert done.returncode == 0, done.stderr
    done = _run_task(gated, "version", *_tools())
    assert "0.1.0" in done.stdout, done.stderr
    done = _run_task(gated, "version", *_tools(), "--", "patch")
    assert done.returncode == 0, done.stderr
    api = _toml(gated / "apps/api/pyproject.toml")["project"]["version"]
    assert api == "0.1.1"
    for name in ("render-engine", "compositor"):
        project = _toml(gated / "packages" / name / "pyproject.toml")["project"]
        assert project["version"] == "0.0.0"


@requires("task")
@pytest.mark.network
@pytest.mark.slow
def test_a_package_fault_fails_the_gate(gated: Path) -> None:
    """Every case runs in one repository, which is installed once. The last
    check is the other direction: the api may import a package.
    """
    member = gated / "packages/render-engine"
    init = member / "src/render_engine/__init__.py"
    failing = member / "tests/test_fail.py"
    cases = (
        ("lint", init, "import os\n"),
        ("typecheck", init, 'x: int = "s"\n'),
        ("test", failing, "def test_x():\n    assert False\n"),
        ("lint", init, "import demo_api\n"),
    )
    for verb, path, text in cases:
        original = path.read_text(encoding="utf-8") if path.exists() else None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text((original or "") + text, encoding="utf-8")
            done = _run_task(gated, verb, *_tools())
            assert done.returncode != 0, f"{verb} passed with {text!r}: {done.stdout}"
        finally:
            if original is None:
                path.unlink()
            else:
                path.write_text(original, encoding="utf-8")

    uses = gated / "apps/api/tests/test_uses_package.py"
    uses.write_text(
        "import render_engine\n\n\ndef test_it():\n    assert render_engine.__spec__\n",
        encoding="utf-8",
    )
    done = _run_task(gated, "test", *_tools())
    assert done.returncode == 0, done.stdout + done.stderr
