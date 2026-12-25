"""`.importlinter` for an archetype with internal packages."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import write_config

from rn_forge.commons.generation import Artifact
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.python import PYTHON
from rn_forge.kiln.composition.manager import load as load_config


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
    return load_config(root)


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


APP_PACKAGES = ["packages/core", "packages/render-engine"]
BOTH_ARCHETYPES = pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL]
)

BELOW_THE_ROOT = """\
; An internal package ships inside demo's release, below it.
[importlinter:contract:packages-stay-below-the-root]
name = Internal packages do not import demo
type = forbidden
source_modules =
    core
    render_engine
forbidden_modules =
    demo
allow_indirect_imports = False
"""


def _app_render(
    root: Path, archetype: str, packages: list[str] | None = APP_PACKAGES
) -> str:
    write_config(root, archetype, name="demo", packages=packages)
    config = load_config(root)
    [artifact] = _importlinter(config, root)
    assert artifact.block is not None
    return artifact.block.render("", artifact.content)


def _app_lint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]
) -> int:
    from importlinter import cli as importlinter_cli

    work = tmp_path / "work"
    work.mkdir()
    text = _app_render(tmp_path / "config", ArchetypeName.PYTHON_APP)
    (work / ".importlinter").write_text(text, encoding="utf-8")
    for relative, content in files.items():
        path = work / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    monkeypatch.chdir(work)
    for source in ("src", "packages/core/src", "packages/render-engine/src"):
        monkeypatch.syspath_prepend(str(work / source))
    return importlinter_cli.lint_imports(config_filename=str(work / ".importlinter"))


@BOTH_ARCHETYPES
def test_app_root_packages_list_the_root_then_each_package(
    tmp_path: Path, archetype: str
) -> None:
    text = _app_render(tmp_path, archetype)
    assert "root_packages =\n    demo\n    core\n    render_engine\n" in text
    assert "root_package =" not in text


@BOTH_ARCHETYPES
def test_app_packages_stay_below_the_root(tmp_path: Path, archetype: str) -> None:
    text = _app_render(tmp_path, archetype)
    assert BELOW_THE_ROOT in text
    assert "packages-import-no-web-framework" not in text
    assert (
        "[importlinter:contract:dependencies-point-inward]" in text
        and "containers =\n    demo\n" in text
    )


def test_app_package_importing_the_root_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {
        "src/demo/__init__.py": "",
        "packages/core/src/core/__init__.py": "import demo\n",
        "packages/render-engine/src/render_engine/__init__.py": "",
    }
    assert _app_lint(tmp_path, monkeypatch, files) != 0


def test_app_root_services_may_import_a_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {
        "src/demo/__init__.py": "",
        "src/demo/services/__init__.py": "import core\n",
        "packages/core/src/core/__init__.py": "",
        "packages/render-engine/src/render_engine/__init__.py": "import core\n",
    }
    assert _app_lint(tmp_path, monkeypatch, files) == 0


@BOTH_ARCHETYPES
def test_app_no_packages_keeps_today_s_file(tmp_path: Path, archetype: str) -> None:
    empty = _app_render(tmp_path / "a", archetype, packages=[])
    absent = _app_render(tmp_path / "b", archetype, packages=None)
    assert empty == absent
    assert "root_package = demo" in empty
    assert "packages-stay-below" not in empty
