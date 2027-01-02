"""The `python` module's seeded starter source."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import Artifact, ArtifactKind

from tests.conftest import new_repo, write_config


from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.base import StarterModule
from rn_forge.kiln.modules.python import PYTHON, starter
from rn_forge.kiln.modules.core.names import module_name
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.composition.tooling import root_groups

TOOL_PATHS = {
    "src/python_tool/main.py",
    "src/python_tool/commands/__init__.py",
    "src/python_tool/commands/hello.py",
    "src/python_tool/product.py",
    "tests/test_cli.py",
    "tests/test_product.py",
}


def _config(root: Path, archetype: str, **kwargs: Any) -> KilnConfig:
    kwargs.setdefault("name", "demo")
    return load_config(write_config(root, archetype, **kwargs))


def _fresh(root: Path, package: str, *names: str) -> None:
    directory = root / "src" / package
    directory.mkdir(parents=True)
    for name in ("__init__.py", *names):
        (directory / name).write_text("", encoding="utf-8")


def _tool(root: Path, archetype: str = ArchetypeName.PYTHON_TOOL) -> KilnConfig:
    return _config(root, archetype, name=ArchetypeName.PYTHON_TOOL)


def test_tool_starter_artifacts(tmp_path: Path) -> None:
    config = _tool(tmp_path)
    _fresh(tmp_path, "python_tool")
    artifacts = starter.render(config, tmp_path)
    assert {a.path for a in artifacts} == TOOL_PATHS
    assert all(a.kind is ArtifactKind.SEEDED for a in artifacts)
    assert all("{{" not in a.content for a in artifacts)
    by_path = {a.path: a.content for a in artifacts}
    assert 'name="python-tool"' in by_path["src/python_tool/product.py"]
    assert "from python_tool.product import PRODUCT" in by_path["tests/test_product.py"]
    assert "from python_tool.main import app" in by_path["tests/test_cli.py"]
    assert "build_tool_app" in by_path["src/python_tool/main.py"]


def test_a_python_tool_gets_the_tool_starter(tmp_path: Path) -> None:
    config = _config(tmp_path, ArchetypeName.PYTHON_TOOL, name="demo")
    _fresh(tmp_path, "demo")
    artifacts = starter.render(config, tmp_path)
    assert {a.path for a in artifacts} == {
        path.replace("python_tool", "demo") for path in TOOL_PATHS
    }


def test_app_starter_has_no_product(tmp_path: Path) -> None:
    config = _tool(tmp_path, ArchetypeName.PYTHON_APP)
    _fresh(tmp_path, "python_tool")
    artifacts = starter.render(config, tmp_path)
    assert {a.path for a in artifacts} == {
        "src/python_tool/main.py",
        "src/python_tool/commands/__init__.py",
        "src/python_tool/commands/hello.py",
        "tests/test_cli.py",
    }
    main = next(a for a in artifacts if a.path.endswith("main.py")).content
    assert "CliApp.from_config" in main
    assert "rn_forge.tooling" not in main


def test_lib_starter_is_per_package(tmp_path: Path) -> None:
    config = _lib(tmp_path, ["packages/alpha-lib"])
    member = tmp_path / "packages" / "alpha-lib" / "src" / "alpha_lib"
    member.mkdir(parents=True)
    (member / "__init__.py").write_text("", encoding="utf-8")
    artifacts = starter.render(config, tmp_path)
    assert {a.path for a in artifacts} == {
        "packages/alpha-lib/src/alpha_lib/settings.py",
        "packages/alpha-lib/tests/test_settings.py",
    }
    assert all(a.kind is ArtifactKind.SEEDED for a in artifacts)
    tests = next(a for a in artifacts if a.path.endswith("test_settings.py"))
    assert "from alpha_lib.settings import" in tests.content

    empty = tmp_path / "empty"
    empty.mkdir()
    assert starter.render(_lib(empty, []), empty) == []


def test_tool_starter_renders_only_into_a_fresh_package(tmp_path: Path) -> None:
    config = _tool(tmp_path)
    assert starter.render(config, tmp_path) == []

    _fresh(tmp_path, "python_tool", "service.py")
    assert starter.render(config, tmp_path) == []

    package = tmp_path / "src" / "python_tool"
    (package / "service.py").unlink()
    assert len(starter.render(config, tmp_path)) == 6

    for name in ("main.py", "product.py"):
        (package / name).write_text("", encoding="utf-8")
    assert len(starter.render(config, tmp_path)) == 6

    assert starter.seedable(
        package, ["main.py", "commands/__init__.py", "commands/hello.py", "product.py"]
    )
    assert not starter.seedable(package, ["main.py"])
    assert not starter.seedable(tmp_path / "missing", [])


def test_the_commands_package_holds_only_its_docstring(tmp_path: Path) -> None:
    config = _tool(tmp_path)
    _fresh(tmp_path, "python_tool")
    by_path = {a.path: a.content for a in starter.render(config, tmp_path)}
    init = ast.parse(by_path["src/python_tool/commands/__init__.py"])
    assert len(init.body) == 1
    node = init.body[0]
    assert isinstance(node, ast.Expr)
    assert isinstance(node.value, ast.Constant)
    assert isinstance(node.value.value, str)
    hello = ast.parse(by_path["src/python_tool/commands/hello.py"])
    assert any(isinstance(n, ast.FunctionDef) and n.name == "hello" for n in hello.body)


def test_a_package_with_an_older_commands_module_is_not_seeded(
    tmp_path: Path,
) -> None:
    config = _tool(tmp_path)
    _fresh(tmp_path, "python_tool", "commands.py")
    assert starter.render(config, tmp_path) == []


def _lib(root: Path, packages: list[str], **kwargs: Any) -> KilnConfig:
    kwargs.setdefault("name", "demo-lib")
    return _config(root, ArchetypeName.PYTHON_LIB, packages=packages, **kwargs)


def _web(
    root: Path, archetype: str, backend: str = "fastapi", extra: str = ""
) -> KilnConfig:
    return _config(root, archetype, backend=backend, tail=extra)


def _fresh_api(root: Path, api_dir: str, *names: str, module: str = "demo_api") -> None:
    directory = root / api_dir / "src" / module
    directory.mkdir(parents=True)
    for name in ("__init__.py", *names):
        (directory / name).write_text("", encoding="utf-8")


def _api_paths(api_dir: str) -> set[str]:
    return {
        f"{api_dir}/src/demo_api/app.py",
        f"{api_dir}/src/demo_api/http/__init__.py",
        f"{api_dir}/src/demo_api/http/items.py",
        f"{api_dir}/src/demo_api/domain/__init__.py",
        f"{api_dir}/src/demo_api/domain/errors.py",
        f"{api_dir}/tests/test_app.py",
    }


def test_fastapi_starter_artifacts(tmp_path: Path) -> None:
    api = tmp_path / "api"
    api.mkdir()
    config = _web(api, ArchetypeName.PYTHON_WEB_API)
    _fresh_api(api, "apps/api")
    artifacts = starter.render(config, api)
    assert {a.path for a in artifacts} == _api_paths("apps/api")
    assert all(a.kind is ArtifactKind.SEEDED for a in artifacts)
    assert all("{{" not in a.content for a in artifacts)
    by_path = {a.path: a.content for a in artifacts}
    app_source = by_path["apps/api/src/demo_api/app.py"]
    assert "from demo_api.http.items import (\n    router,\n)" in app_source
    assert "from demo_api.domain.errors import (\n    ItemNotFound,\n)" in app_source
    assert 'title="demo"' in by_path["apps/api/src/demo_api/app.py"]
    assert (
        "from demo_api.app import (\n    app,\n)"
        in by_path["apps/api/tests/test_app.py"]
    )

    moved = tmp_path / "moved"
    moved.mkdir()
    config = _web(moved, ArchetypeName.PYTHON_WEB_APP, extra='api_dir = "services/api"')
    _fresh_api(moved, "services/api")
    artifacts = starter.render(config, moved)
    assert {a.path for a in artifacts} == _api_paths("services/api")

    django = tmp_path / "django"
    django.mkdir()
    config = _web(django, ArchetypeName.PYTHON_WEB_API, backend="django")
    _fresh_api(django, "apps/api")
    assert starter.render(config, django) == []


def test_web_api_starter_renders_only_into_a_fresh_package(tmp_path: Path) -> None:
    config = _web(tmp_path, ArchetypeName.PYTHON_WEB_API)
    assert starter.render(config, tmp_path) == []
    _fresh_api(tmp_path, "apps/api", "other.py")
    package = tmp_path / "apps/api/src/demo_api"
    assert not starter.seedable(package, list(starter._API_SRC))
    assert starter.render(config, tmp_path) == []
    (package / "other.py").unlink()
    assert len(starter.render(config, tmp_path)) == 6


def test_the_fastapi_starter_keeps_kiln_s_contracts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from importlinter import cli as importlinter_cli

    config = _web(tmp_path, ArchetypeName.PYTHON_WEB_API)
    _fresh_api(tmp_path, "apps/api")
    for artifact in PYTHON.artifacts(config, tmp_path):
        path = tmp_path / artifact.path
        path.parent.mkdir(parents=True, exist_ok=True)
        text = artifact.content
        if artifact.block is not None:
            text = artifact.block.render("", artifact.content)
        path.write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path / "apps/api/src"))
    result = importlinter_cli.lint_imports(
        config_filename=str(tmp_path / ".importlinter")
    )
    assert result == 0


def test_item_not_found_is_a_problem_error(tmp_path: Path) -> None:
    config = _web(tmp_path, ArchetypeName.PYTHON_WEB_API)
    _fresh_api(tmp_path, "apps/api")
    by_path = {a.path: a.content for a in starter.render(config, tmp_path)}
    errors = by_path["apps/api/src/demo_api/domain/errors.py"]
    assert "class ItemNotFound(ProblemError)" in errors


def test_the_starter_list_route_returns_a_typed_page(tmp_path: Path) -> None:
    config = _web(tmp_path, ArchetypeName.PYTHON_WEB_API)
    _fresh_api(tmp_path, "apps/api")
    by_path = {a.path: a.content for a in starter.render(config, tmp_path)}
    items = by_path["apps/api/src/demo_api/http/items.py"]
    assert "-> Page[ItemOut]" in items
    assert "class ItemOut(WireModel)" in items
    assert "dict[str, object]" not in items


def test_httpx_is_a_dev_dependency(tmp_path: Path) -> None:
    from rn_forge.kiln.modules.python import scaffold

    config = _web(tmp_path, ArchetypeName.PYTHON_WEB_API)
    raw = tmp_path.parent / f"{tmp_path.name}-raw"
    raw.mkdir()
    scaffold.scaffold_backend(raw, config)
    scaffold.reconcile_backend(raw, tmp_path, config, root_groups(config))
    document = tomllib.loads(
        (tmp_path / "apps/api/pyproject.toml").read_text(encoding="utf-8")
    )
    dev = document["dependency-groups"]["dev"]
    assert "uvicorn>=0.30" in dev
    assert "httpx>=0.28.1" in dev
    assert dev.index("httpx>=0.28.1") < dev.index("uvicorn>=0.30")


def test_new_records_seeded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "demo"
    new_repo(
        directory,
        archetype=ArchetypeName.PYTHON_WEB_API,
        backend="fastapi",
        yes=True,
        allow_untested=True,
    )
    entries = json.loads(
        (directory / ".rn-forge" / "kiln" / "state.json").read_text(encoding="utf-8")
    )["entries"]
    for path in _api_paths("apps/api"):
        assert entries[path]["kind"] == "seeded"


LONG_NAME = "-".join(["abcdefg"] * 4) + "-abcdefgh"
assert len(LONG_NAME) == 40


def _assert_formatter_stable(root: Path, artifacts: list[Artifact]) -> None:
    paths: list[str] = []
    for artifact in artifacts:
        if not artifact.path.endswith(".py"):
            continue
        target = root / "out" / artifact.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(artifact.content, encoding="utf-8")
        paths.append(str(target))
    assert paths
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--isolated",
            "--check",
            "--diff",
            *paths,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("name", ["t", "tool", ArchetypeName.PYTHON_TOOL, LONG_NAME])
@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_LIB],
)
def test_starter_is_formatter_stable_at_any_name(
    tmp_path: Path, name: str, archetype: str
) -> None:
    if archetype == ArchetypeName.PYTHON_LIB:
        config = _lib(tmp_path, [f"packages/{name}"], name=name)
        _fresh(tmp_path / "packages" / name, module_name(name))
    else:
        config = _config(tmp_path, archetype, name=name)
        _fresh(tmp_path, module_name(name))
    artifacts = starter.render(config, tmp_path)
    assert artifacts
    _assert_formatter_stable(tmp_path, artifacts)


@pytest.mark.parametrize("name", ["demo", LONG_NAME])
def test_web_api_starter_is_formatter_stable(tmp_path: Path, name: str) -> None:
    config = _config(
        tmp_path, ArchetypeName.PYTHON_WEB_API, name=name, backend="fastapi"
    )
    _fresh_api(tmp_path, "apps/api", module=module_name(f"{name}-api"))
    artifacts = starter.render(config, tmp_path)
    assert artifacts
    _assert_formatter_stable(tmp_path, artifacts)


def test_python_starters_are_its_starter_paths(tmp_path: Path) -> None:
    assert isinstance(PYTHON, StarterModule)
    config = _tool(tmp_path)
    _fresh(tmp_path, "python_tool")
    expected = {a.path for a in starter.render(config, tmp_path)}
    assert expected
    assert set(PYTHON.starters(config, tmp_path)) == expected

    (tmp_path / "src" / "python_tool" / "service.py").write_text("", encoding="utf-8")
    assert not PYTHON.starters(config, tmp_path)


def test_starter_flags_leave_docs_site_to_new() -> None:
    assert (
        starter.starter_flags(ArchetypeName.DOCS_SITE, "demo", "demo", start=None) == {}
    )


def test_starter_flags_without_a_file_are_unchanged() -> None:
    cli = {
        "name": "demo",
        "help": "The demo command line.",
        "distribution": "demo",
        "commands": [{"name": "hello", "target": "demo.commands.hello:hello"}],
    }
    assert starter.starter_flags(
        ArchetypeName.PYTHON_TOOL, "demo", "demo", start=None
    ) == {"cli": cli, "lifecycle": {"product": "demo.product:PRODUCT"}}
    assert starter.starter_flags(
        ArchetypeName.PYTHON_APP, "demo", "demo", start=None
    ) == {"cli": cli}
    assert (
        starter.starter_flags(ArchetypeName.PYTHON_LIB, "demo", "demo", start=None)
        == {}
    )


def test_starter_flags_keep_the_name_and_help_of_the_file() -> None:
    start = {"cli": {"name": "bill", "help": "Bill things."}}

    cli = starter.starter_flags(ArchetypeName.PYTHON_TOOL, "demo", "demo", start=start)[
        "cli"
    ]

    assert cli == {
        "distribution": "demo",
        "commands": [{"name": "hello", "target": "demo.commands.hello:hello"}],
    }


_OTHER_VALUES = {
    "cli.distribution": "other",
    "cli.commands": [{"name": "bye", "target": "demo.commands.bye:bye"}],
    "lifecycle.product": "demo.other:PRODUCT",
}


@pytest.mark.parametrize(
    "keys", [[key] for key in _OTHER_VALUES] + [list(_OTHER_VALUES)]
)
def test_starter_flags_refuse_what_the_repository_does_not_have(
    keys: list[str],
) -> None:
    start: dict[str, dict[str, object]] = {}
    for key in keys:
        table, name = key.split(".")
        start.setdefault(table, {})[name] = _OTHER_VALUES[key]

    with pytest.raises(AppException) as raised:
        starter.starter_flags(ArchetypeName.PYTHON_TOOL, "demo", "demo", start=start)

    assert "new.config-later" in str(raised.value)
    for key in _OTHER_VALUES:
        assert (key in str(raised.value)) is (key in keys)


def test_starter_flags_pass_a_value_equal_to_the_one_kiln_creates() -> None:
    start = {
        "cli": {
            "distribution": "demo",
            "commands": [{"name": "hello", "target": "demo.commands.hello:hello"}],
        },
        "lifecycle": {"product": "demo.product:PRODUCT"},
    }

    assert starter.starter_flags(
        ArchetypeName.PYTHON_TOOL, "demo", "demo", start=start
    ) == starter.starter_flags(ArchetypeName.PYTHON_TOOL, "demo", "demo", start=None)


def test_tool_main_reads_the_packaged_declaration(tmp_path: Path) -> None:
    config = _tool(tmp_path)
    _fresh(tmp_path, "python_tool")

    main = {a.path: a.content for a in starter.render(config, tmp_path)}[
        "src/python_tool/main.py"
    ]

    assert 'files("python_tool").joinpath("cli.toml")' in main
    assert ".rn-forge" not in main


def test_tool_product_is_a_python_tool(tmp_path: Path) -> None:
    config = _tool(tmp_path)
    _fresh(tmp_path, "python_tool")
    by_path = {a.path: a.content for a in starter.render(config, tmp_path)}
    product = by_path["src/python_tool/product.py"]
    assert "class Tool(PythonTool)" in product
    assert "def artifacts" not in product


@pytest.mark.parametrize(
    "name", ["demo", "python-web-app-backend-fastapi-frontend-angular"]
)
def test_fastapi_starter_passes_ruff_at_any_name(tmp_path: Path, name: str) -> None:
    config = _config(
        tmp_path, ArchetypeName.PYTHON_WEB_APP, name=name, backend="fastapi"
    )
    _fresh_api(tmp_path, "apps/api", module=module_name(f"{name}-api"))
    artifacts = starter.render(config, tmp_path)
    assert artifacts
    for artifact in artifacts:
        target = tmp_path / artifact.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(artifact.content, encoding="utf-8")
    for args in (
        ["check", "--isolated", "--extend-select", "I"],
        ["format", "--isolated", "--check", "--diff"],
    ):
        result = subprocess.run(
            [sys.executable, "-m", "ruff", *args, "src", "tests"],
            cwd=tmp_path / "apps" / "api",
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout
