"""`.importlinter` for a web archetype with internal packages."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import write_config

from rn_forge.commons.generation import Artifact
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.python import PYTHON


def _importlinter(config: KilnConfig, root: Path) -> list[Artifact]:
    return [a for a in PYTHON.artifacts(config, root) if a.path == ".importlinter"]


PACKAGES = ["packages/render-engine", "packages/compositor"]

BELOW_THE_API = """\
; An internal package ships inside demo_api's release, below it.
[importlinter:contract:packages-stay-below-the-api]
name = Internal packages do not import demo_api
type = forbidden
source_modules =
    render_engine
    compositor
forbidden_modules =
    demo_api
allow_indirect_imports = False
"""

NO_FRAMEWORK = """\
; An internal package has no entry points, so no part of it imports the web framework.
[importlinter:contract:packages-import-no-web-framework]
name = Internal packages import no web framework
type = forbidden
source_modules =
    render_engine
    compositor
forbidden_modules =
    fastapi
    starlette
allow_indirect_imports = False
"""


def _config(
    root: Path,
    archetype: str = ArchetypeName.PYTHON_WEB_APP,
    packages: list[str] | None = None,
) -> KilnConfig:
    write_config(
        root,
        archetype,
        name="demo",
        backend="fastapi",
        frontend="angular" if archetype == ArchetypeName.PYTHON_WEB_APP else None,
        packages=packages,
    )
    return KilnConfig.load(root)


def _render(root: Path, packages: list[str] | None = PACKAGES) -> str:
    config = _config(root, packages=packages)
    [artifact] = _importlinter(config, root)
    assert artifact.block is not None
    return artifact.block.render("", artifact.content)


def test_root_packages_list_the_api_then_each_package(tmp_path: Path) -> None:
    text = _render(tmp_path)
    assert "root_packages =\n    demo_api\n    render_engine\n    compositor\n" in text
    assert "root_package =" not in text


def test_the_frameworks_contract_covers_the_packages(tmp_path: Path) -> None:
    text = _render(tmp_path)
    section = text.split("[importlinter:contract:frameworks-come-from-rn-forge]")[
        1
    ].split("forbidden_modules =")[0]
    assert (
        "source_modules =\n    demo_api\n    render_engine\n    compositor\n" in section
    )


def test_packages_have_their_two_contracts(tmp_path: Path) -> None:
    assert BELOW_THE_API in _render(tmp_path)
    assert NO_FRAMEWORK in _render(tmp_path)
    api = tmp_path / "api"
    config = _config(api, ArchetypeName.PYTHON_WEB_API, PACKAGES)
    [artifact] = _importlinter(config, api)
    assert artifact.block is not None
    text = artifact.block.render("", artifact.content)
    assert BELOW_THE_API in text
    assert NO_FRAMEWORK in text


def _lint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]
) -> int:
    from importlinter import cli as importlinter_cli

    work = tmp_path / "work"
    work.mkdir()
    (work / ".importlinter").write_text(_render(tmp_path / "config"), encoding="utf-8")
    roots = {
        "apps/api/src/demo_api/__init__.py": "",
        "packages/render-engine/src/render_engine/__init__.py": "",
        "packages/compositor/src/compositor/__init__.py": "",
    }
    roots.update(files)
    for relative, text in roots.items():
        path = work / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.chdir(work)
    for source in (
        "apps/api/src",
        "packages/render-engine/src",
        "packages/compositor/src",
    ):
        monkeypatch.syspath_prepend(str(work / source))
    return importlinter_cli.lint_imports(config_filename=str(work / ".importlinter"))


def test_a_package_importing_the_api_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {
        "packages/render-engine/src/render_engine/__init__.py": "import demo_api\n"
    }
    assert _lint(tmp_path, monkeypatch, files) != 0


def test_a_package_importing_fastapi_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {"packages/render-engine/src/render_engine/__init__.py": "import fastapi\n"}
    assert _lint(tmp_path, monkeypatch, files) != 0


def test_packages_may_import_each_other_and_the_api_may_import_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {
        "packages/compositor/src/compositor/__init__.py": "import render_engine\n",
        "apps/api/src/demo_api/__init__.py": "import compositor\n",
    }
    assert _lint(tmp_path, monkeypatch, files) == 0


def test_no_packages_keeps_today_s_file(tmp_path: Path) -> None:
    empty = _render(tmp_path / "a", packages=[])
    absent = _render(tmp_path / "b", packages=None)
    assert empty == absent
    assert "root_package = demo_api" in empty
    assert "packages-stay-below-the-api" not in empty
