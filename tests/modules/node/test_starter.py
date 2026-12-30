"""The `node` module's seeded Angular starter."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from unittest import mock

import pytest
from tests.conftest import requires
from rn_forge.commons.generation import Artifact, ArtifactKind

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.base import StarterModule
from rn_forge.kiln.modules.node import NODE
from rn_forge.kiln.modules.node.angular import NGKIT_RANGE, add_ngkit
from rn_forge.kiln.modules.node.scaffold import reconcile_node
from rn_forge.kiln.composition.tooling import write_root
from rn_forge.kiln.modules.python.scaffold import reconcile_backend, scaffold_backend
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.composition.tooling import root_groups


def scaffold(root: Path, config: KilnConfig) -> None:
    """Write the tooling root, or `uv init` into *root* and reconcile it."""
    if not config.manifest.python_product:
        root.mkdir(parents=True, exist_ok=True)
        write_root(root, config)
        return
    raw = root.parent / f"{root.name}-raw"
    raw.mkdir()
    scaffold_backend(raw, config)
    reconcile_backend(raw, root, config, root_groups(config))


FIXTURE = Path(__file__).parents[2] / "fixtures" / "scaffold" / "nx-angular"

WEB_CONFIG = """
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "{archetype}"

[archetype."{archetype}"]
backend = "fastapi"
{extra}
"""


def _config(
    root: Path, *, archetype: str = ArchetypeName.PYTHON_WEB_APP, extra: str
) -> KilnConfig:
    path = root / ".rn-forge" / "kiln" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(
        WEB_CONFIG.format(archetype=archetype, extra=extra), encoding="utf-8"
    )
    return load_config(root)


def _starter(config: KilnConfig, root: Path) -> tuple[Artifact, ...]:
    """`NODE.artifacts` less the Prettier files which have their own tests."""
    return tuple(
        a
        for a in NODE.artifacts(config, root)
        if a.path not in {".prettierrc", ".prettierignore", "openapi-ts.config.ts"}
    )


def _stock(root: Path, web_dir: str, *, ngkit: bool = True) -> None:
    dependencies = {"@rn-forge/ng": NGKIT_RANGE} if ngkit else {}
    (root / "package.json").write_text(
        json.dumps({"dependencies": dependencies}), encoding="utf-8"
    )
    app = root / web_dir / "src" / "app"
    app.mkdir(parents=True)
    (app / "app.config.ts").write_text("// stock\n", encoding="utf-8")


def _paths(web_dir: str) -> set[str]:
    return {
        f"{web_dir}/src/app/app.config.ts",
        f"{web_dir}/src/app/app.config.spec.ts",
        f"{web_dir}/src/app/app.ts",
        f"{web_dir}/src/app/app.html",
        f"{web_dir}/src/app/app.spec.ts",
        f"{web_dir}/proxy.conf.mjs",
    }


def test_angular_starter_artifacts(tmp_path: Path) -> None:
    config = _config(tmp_path, extra='frontend = "angular"')
    _stock(tmp_path, "apps/web")
    artifacts = _starter(config, tmp_path)
    assert {a.path for a in artifacts} == _paths("apps/web")
    assert all(a.kind is ArtifactKind.SEEDED for a in artifacts)
    assert all("{{ name }}" not in a.content for a in artifacts)
    by_path = {a.path: a.content for a in artifacts}
    assert "appName: 'demo'" in by_path["apps/web/src/app/app.config.ts"]
    assert "LocalStorageService" in by_path["apps/web/src/app/app.config.spec.ts"]


def test_angular_config_registers_the_error_interceptor_once(tmp_path: Path) -> None:
    config = _config(tmp_path, extra='frontend = "angular"')
    _stock(tmp_path, "apps/web")
    by_path = {a.path: a.content for a in _starter(config, tmp_path)}
    app_config = by_path["apps/web/src/app/app.config.ts"]
    assert "provideHeyApiClient(client)" in app_config
    assert "provideAppInitializer" in app_config
    assert "interceptors.error.exists(keepHttpErrorResponse)" in app_config
    assert app_config.count("interceptors.error.use(") == 1


def test_starter_paths(tmp_path: Path) -> None:
    config = _config(tmp_path, extra='frontend = "angular"')
    _stock(tmp_path, "apps/web")
    artifacts = _starter(config, tmp_path)
    assert {a.path for a in artifacts} == _paths("apps/web")
    assert all(a.kind is ArtifactKind.SEEDED for a in artifacts)
    assert all("{{ name }}" not in a.content for a in artifacts)
    by_path = {a.path: a.content for a in artifacts}
    assert "{{ title }}" in by_path["apps/web/src/app/app.html"]
    assert "@if (page(); as page)" in by_path["apps/web/src/app/app.html"]
    app_ts = by_path["apps/web/src/app/app.ts"]
    assert "title = 'demo'" in app_ts
    assert "itemsList" in app_ts
    assert "HttpClient" not in app_ts
    assert "interface ItemsPage" not in app_ts
    assert "interface Problem" not in app_ts


def test_node_starters_include_the_proxy_config(tmp_path: Path) -> None:
    assert isinstance(NODE, StarterModule)
    config = _config(tmp_path, extra='frontend = "angular"')
    _stock(tmp_path, "apps/web")
    paths = NODE.starters(config, tmp_path)
    assert "apps/web/proxy.conf.mjs" in paths
    assert set(paths) == _paths("apps/web")


def test_the_proxy_follows_api_port(tmp_path: Path) -> None:
    config = _config(tmp_path, extra='frontend = "angular"')
    _stock(tmp_path, "apps/web")
    by_path = {a.path: a.content for a in _starter(config, tmp_path)}
    proxy = by_path["apps/web/proxy.conf.mjs"]
    assert "process.env.API_PORT ?? 8000" in proxy
    assert "'/v1'" in proxy


def test_web_dir_moves_the_paths(tmp_path: Path) -> None:
    config = _config(tmp_path, extra='frontend = "angular"\nweb_dir = "services/web"')
    _stock(tmp_path, "services/web")
    assert {a.path for a in _starter(config, tmp_path)} == _paths("services/web")


def test_no_stock_config_gives_nothing(tmp_path: Path) -> None:
    config = _config(tmp_path, extra='frontend = "angular"')
    assert _starter(config, tmp_path) == ()


def test_no_ngkit_dependency_gives_nothing(tmp_path: Path) -> None:
    config = _config(tmp_path, extra='frontend = "angular"')
    _stock(tmp_path, "apps/web", ngkit=False)
    assert _starter(config, tmp_path) == ()
    (tmp_path / "package.json").unlink()
    assert _starter(config, tmp_path) == ()
    (tmp_path / "package.json").write_text("{not json", encoding="utf-8")
    assert _starter(config, tmp_path) == ()


def test_other_archetype_or_frontend_gives_nothing(tmp_path: Path) -> None:
    api = _config(tmp_path / "api", archetype=ArchetypeName.PYTHON_WEB_API, extra="")
    _stock(tmp_path / "api", "apps/web")
    assert _starter(api, tmp_path / "api") == ()
    react = _config(tmp_path / "react", extra='frontend = "react"')
    _stock(tmp_path / "react", "apps/web")
    assert _starter(react, tmp_path / "react") == ()


@pytest.mark.parametrize("web_dir", ["apps/web", "services/web"])
def test_reconcile_replaces_the_stock_config(tmp_path: Path, web_dir: str) -> None:
    config = _config(
        tmp_path / "root",
        extra=f'frontend = "angular"\nweb_dir = "{web_dir}"',
    )
    root = tmp_path / "root"
    scaffold(root, config)
    workspace = tmp_path / "workspace"
    shutil.copytree(FIXTURE, workspace)
    # The captured Nx workspace predates `pnpm add`, which the scaffold runs.
    manifest = workspace / "package.json"
    package = json.loads(manifest.read_text(encoding="utf-8"))
    package["dependencies"]["@rn-forge/ng"] = NGKIT_RANGE
    manifest.write_text(json.dumps(package), encoding="utf-8")

    reconcile_node(root, workspace, config)

    app = root / web_dir / "src" / "app"
    assert "provideRnForgeCoreConfig" in (app / "app.config.ts").read_text(
        encoding="utf-8"
    )
    assert (app / "app.config.spec.ts").is_file()


def _reconciled(tmp_path: Path, web_dir: str, *, ngkit: bool) -> Path:
    root = tmp_path / "root"
    config = _config(root, extra=f'frontend = "angular"\nweb_dir = "{web_dir}"')
    scaffold(root, config)
    workspace = tmp_path / "workspace"
    shutil.copytree(FIXTURE, workspace)
    if ngkit:
        manifest = workspace / "package.json"
        package = json.loads(manifest.read_text(encoding="utf-8"))
        package["dependencies"]["@rn-forge/ng"] = NGKIT_RANGE
        manifest.write_text(json.dumps(package), encoding="utf-8")
    reconcile_node(root, workspace, config)
    return root


@pytest.mark.parametrize("web_dir", ["apps/web", "services/web"])
def test_reconcile_wires_the_proxy(tmp_path: Path, web_dir: str) -> None:
    root = _reconciled(tmp_path, web_dir, ngkit=True)
    project = json.loads((root / web_dir / "project.json").read_text(encoding="utf-8"))
    assert (
        project["targets"]["serve"]["options"]["proxyConfig"]
        == f"{web_dir}/proxy.conf.mjs"
    )
    assert project["targets"]["serve"]["executor"] == "@angular/build:dev-server"
    assert (root / web_dir / "proxy.conf.mjs").is_file()
    assert not (root / web_dir / "src" / "app" / "nx-welcome.ts").exists()
    app_ts = (root / web_dir / "src" / "app" / "app.ts").read_text(encoding="utf-8")
    assert "NxWelcome" not in app_ts


def test_no_starter_no_proxy(tmp_path: Path) -> None:
    root = _reconciled(tmp_path, "apps/web", ngkit=False)
    project = json.loads(
        (root / "apps/web" / "project.json").read_text(encoding="utf-8")
    )
    assert "proxyConfig" not in project["targets"]["serve"].get("options", {})
    assert (root / "apps/web" / "src" / "app" / "nx-welcome.ts").is_file()
    assert not (root / "apps/web" / "proxy.conf.mjs").exists()


def test_add_ngkit_adds_the_ngkit_dependency(tmp_path: Path) -> None:
    calls: list[tuple[str, tuple[str, ...], object]] = []

    def run(name: str, *args: str, **kwargs: object) -> None:
        calls.append((name, args, kwargs.get("cwd")))

    with mock.patch(
        "rn_forge.commons.runtime.subprocess.Process.execute", side_effect=run
    ):
        add_ngkit(tmp_path)

    assert calls == [
        ("ngkit-core", ("pnpm", "add", "@rn-forge/ng@^0.9.0"), str(tmp_path))
    ]


@requires("pnpm")
@pytest.mark.network
@pytest.mark.slow
def test_new_records_seeded(rendered) -> None:
    directory = rendered(ArchetypeName.PYTHON_WEB_APP)
    entries = json.loads(
        (directory / ".rn-forge" / "kiln" / "state.json").read_text(encoding="utf-8")
    )["entries"]
    for path in _paths("apps/web"):
        assert entries[path]["kind"] == "seeded"


def test_ngkit_range_carets_the_pinned_release() -> None:
    assert NGKIT_RANGE == "^0.9.0"
