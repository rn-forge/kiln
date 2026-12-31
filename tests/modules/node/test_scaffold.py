"""The reconcile, tested offline against the captured frontend scaffold.

No test here runs `pnpm`: `tests/fixtures/scaffold/nx-angular/` stands
in for a live `create-nx-workspace` + `@nx/angular:application` run, copied
into a temporary workspace directory and folded into a temporary root that
already holds a `python-web-app` scaffold.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from unittest import mock
from pathlib import Path

import pytest
from tests.conftest import write_config

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.runtime.subprocess import Process

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.node import angular
from rn_forge.kiln.modules.node.angular import (
    VITEST_COVERAGE,
    scaffold_angular,
)
from rn_forge.kiln.composition.registry import builtin
from rn_forge.kiln.modules.python.artifacts import render
from rn_forge.kiln.modules.node.scaffold import (
    _RELEASE_TARGET_DEFAULTS,
    generate_client,
    reconcile_node,
    scaffold_node,
)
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
UV_FIXTURE = Path(__file__).parents[2] / "fixtures" / "scaffold" / "uv" / ".gitignore"


def _root(tmp_path: Path, *, extra: str = "", frontend: str = "angular") -> Path:
    """A root with the `python`/uv side of a `python-web-app` scaffold done."""
    root = tmp_path / "root"
    write_config(
        root,
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        backend="fastapi",
        frontend=frontend,
        tail=f"{extra}\n" if extra else "",
    )
    scaffold(root, load_config(root))
    return root


def _workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / "workspace"
    shutil.copytree(FIXTURE, workspace)
    return workspace


def test_angular_scaffold_has_its_own_git_boundary(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("*\n", encoding="utf-8")
    raw = tmp_path / "frontend"
    raw.mkdir()
    execute = Process.execute

    def run(name: str, *args: str, **kwargs: object) -> None:
        if args[0] == "git":
            execute(name, *args, cwd=str(raw))
        elif name == "nx-workspace":
            assert (raw / ".git").is_dir()
            shutil.copytree(FIXTURE, raw / "workspace")

    with mock.patch(
        "rn_forge.commons.runtime.subprocess.Process.execute", side_effect=run
    ):
        workspace = scaffold_angular(raw)

    boundary = execute(
        "git-root", "git", "rev-parse", "--show-toplevel", cwd=str(workspace)
    )
    assert boundary.stdout is not None
    assert Path(boundary.stdout.strip()).resolve() == raw.resolve()
    assert not (workspace / ".git").exists()


def test_reconcile_moves_fixture_into_root(tmp_path: Path) -> None:
    root = _root(tmp_path)
    workspace = _workspace(tmp_path)
    config = load_config(root)

    reconcile_node(root, workspace, config)

    assert (root / "nx.json").is_file()
    assert (root / "package.json").is_file()
    assert (root / "apps" / "web" / "project.json").is_file()
    assert not (root / "workspace").exists()


def test_reconcile_drops_scaffolder_readme(tmp_path: Path) -> None:
    root = _root(tmp_path)
    workspace = _workspace(tmp_path)
    assert (workspace / "README.md").is_file()

    reconcile_node(root, workspace, load_config(root))

    assert not (root / "README.md").exists()


def test_reconcile_appends_scaffolder_gitignore(tmp_path: Path) -> None:
    root = _root(tmp_path)
    workspace = _workspace(tmp_path)
    fixture_gitignore = (workspace / ".gitignore").read_text(encoding="utf-8")
    config = load_config(root)

    reconcile_node(root, workspace, config)

    body = (root / ".gitignore").read_text(encoding="utf-8")
    for line in fixture_gitignore.splitlines():
        if line.strip():
            assert line in body


def test_reconcile_composes_uv_then_nx_once(tmp_path: Path) -> None:
    root = _root(tmp_path)
    uv_body = (root / ".gitignore").read_text(encoding="utf-8")
    workspace = _workspace(tmp_path)
    nx_body = (workspace / ".gitignore").read_text(encoding="utf-8")

    reconcile_node(root, workspace, load_config(root))

    assert uv_body == "## uv ##\n" + UV_FIXTURE.read_text(encoding="utf-8")
    assert (root / ".gitignore").read_text(encoding="utf-8") == (
        uv_body + "\n## nx ##\n" + nx_body.rstrip("\n") + "\n"
    )


def test_reconcile_renames_web_dir_and_rewrites_project_json(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, extra='web_dir = "apps/frontend"')
    workspace = _workspace(tmp_path)
    config = load_config(root)

    reconcile_node(root, workspace, config)

    assert not (root / "apps" / "web").exists()
    project = DocumentUtils.read(root / "apps" / "frontend" / "project.json")
    assert project["root"] == "apps/frontend"
    assert project["sourceRoot"] == "apps/frontend/src"


def test_a_custom_web_dir_leaves_no_scaffold_path(tmp_path: Path) -> None:
    root = _root(tmp_path, extra='web_dir = "apps/portal"')
    workspace = _workspace(tmp_path)

    reconcile_node(root, workspace, load_config(root))

    text = (root / "apps" / "portal" / "project.json").read_text(encoding="utf-8")
    project = DocumentUtils.read(root / "apps" / "portal" / "project.json")
    assert "apps/web" not in text
    assert project["name"] == "web"
    assert project["targets"]["build"]["options"]["outputPath"] == "dist/apps/portal"


def test_reconcile_refuses_a_root_that_already_holds_readme(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path)
    (root / "README.md").write_text("existing\n", encoding="utf-8")
    workspace = _workspace(tmp_path)
    config = load_config(root)

    with pytest.raises(AppException, match="README.md"):
        reconcile_node(root, workspace, config)


def test_no_kiln_artifact_lies_under_web_dir(tmp_path: Path) -> None:
    root = _root(tmp_path)
    config = load_config(root)

    for artifact in render(config):
        assert not artifact.key.startswith("apps/web")


def test_dispatch_rejects_a_frontend_with_no_scaffolder(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, frontend="react")
    config = load_config(root)

    with mock.patch("rn_forge.commons.runtime.subprocess.Process.execute") as run:
        with pytest.raises(AppException, match="react"):
            scaffold_node(root, config)

    run.assert_not_called()


def test_frontend_module_owns_the_frontend_option() -> None:
    registry = builtin()
    owners = [
        m.name
        for m in registry.modules
        if any(o.flag == "frontend" for o in m.options())
    ]
    assert owners == ["node"]


def test_reconcile_node_leaves_the_raw_tree_untouched(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, extra='web_dir = "apps/frontend"')
    workspace = _workspace(tmp_path)
    before = {p: p.read_bytes() for p in sorted(workspace.rglob("*")) if p.is_file()}
    config = load_config(root)

    reconcile_node(root, workspace, config)

    after = {p: p.read_bytes() for p in sorted(workspace.rglob("*")) if p.is_file()}
    assert before == after
    assert (root / "apps" / "frontend" / "project.json").is_file()


LIB_CONFIG = """
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "node-lib"

[docs]
profile = "mkdocs"
"""


def _lib_root(tmp_path: Path) -> Path:
    """A root with the `python`/uv side of a `node-lib` scaffold done."""
    root = tmp_path / "root"
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(LIB_CONFIG, encoding="utf-8")
    scaffold(root, load_config(root))
    return root


def test_node_lib_is_shipped_and_loads() -> None:
    assert ArchetypeName.NODE_LIB in archetypes.shipped()
    manifest = archetypes.load(ArchetypeName.NODE_LIB)
    assert manifest.name == ArchetypeName.NODE_LIB
    assert manifest.dependencies.required == []
    assert manifest.dependencies.allowed == []
    assert manifest.modules == [
        "core",
        "node",
        "docs",
        "tasks",
        "cicd",
        "instructions",
    ]


def _scaffold_calls(root: Path, raw: Path) -> tuple[Path | None, list[mock.call]]:
    (raw / "workspace").mkdir()
    (raw / "workspace" / "package.json").write_text("{}\n", encoding="utf-8")
    with mock.patch("rn_forge.commons.runtime.subprocess.Process.execute") as run:
        workspace = scaffold_node(raw, load_config(root))
    return workspace, run.call_args_list


_SHARED_STEPS = [
    "nx-git-boundary",
    "nx-workspace",
    "nx-angular-plugin",
    "nx-angular-app",
    "coverage-v8",
    "prettier",
    "nx-install",
]


def test_node_lib_scaffolds_the_app_then_removes_it(tmp_path: Path) -> None:
    root = _lib_root(tmp_path)
    raw = tmp_path / "frontend"
    raw.mkdir()

    workspace, calls = _scaffold_calls(root, raw)

    assert workspace == raw / "workspace"
    assert [c.args[0] for c in calls] == [*_SHARED_STEPS, "nx-remove-app"]


def test_web_app_adds_ngkit_after_install_and_keeps_the_app(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path)
    raw = tmp_path / "frontend"
    raw.mkdir()

    _, calls = _scaffold_calls(root, raw)

    assert [c.args[0] for c in calls] == [
        *_SHARED_STEPS,
        "ngkit-core",
        "openapi-ts",
    ]


def test_nx_remove_app_removes_web_in_the_workspace(tmp_path: Path) -> None:
    root = _lib_root(tmp_path)
    raw = tmp_path / "frontend"
    raw.mkdir()

    workspace, calls = _scaffold_calls(root, raw)

    remove = calls[-1]
    assert remove.args == (
        "nx-remove-app",
        "pnpm",
        "nx",
        "g",
        "@nx/workspace:remove",
        "web",
        "--forceRemove",
        "--interactive=false",
    )
    assert remove.kwargs["cwd"] == str(workspace)


def test_python_web_api_has_no_node_scaffold(tmp_path: Path) -> None:
    root = tmp_path / "root"
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(
        'schema_version = 1\n\n[repository]\nname = "demo"\nowner = "rn-forge"\n'
        'archetype = "python-web-api"\n\n[archetype."python-web-api"]\n'
        'backend = "fastapi"\n',
        encoding="utf-8",
    )
    raw = tmp_path / "frontend"
    raw.mkdir()

    workspace, calls = _scaffold_calls(root, raw)

    assert workspace is None
    assert calls == []


def _reconciled(tmp_path: Path, *, lib: bool) -> tuple[Path, KilnConfig]:
    root = _lib_root(tmp_path) if lib else _root(tmp_path)
    workspace = _workspace(tmp_path)
    if lib:
        shutil.rmtree(workspace / "apps")
    config = load_config(root)
    reconcile_node(root, workspace, config)
    return root, config


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_writes_nvmrc_for_both(tmp_path: Path, lib: bool) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    assert (root / ".nvmrc").read_text(encoding="utf-8") == "24\n"


def test_a_fixed_node_lib_starts_a_changelog(tmp_path: Path) -> None:
    root, _ = _reconciled(tmp_path, lib=True)

    assert (root / "CHANGELOG.md").read_text(encoding="utf-8") == (
        "# Changelog\n\n## [Unreleased]\n"
    )


def test_a_web_app_has_no_changelog(tmp_path: Path) -> None:
    root, _ = _reconciled(tmp_path, lib=False)

    assert not (root / "CHANGELOG.md").exists()


def test_an_independent_node_lib_has_no_root_changelog(tmp_path: Path) -> None:
    root = tmp_path / "root"
    config_path = root / ".rn-forge" / "kiln" / "config.toml"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(
        LIB_CONFIG + '\n[archetype.node-lib]\nrelease_group = "independent"\n',
        encoding="utf-8",
    )
    scaffold(root, load_config(root))
    workspace = _workspace(tmp_path)
    shutil.rmtree(workspace / "apps")
    reconcile_node(root, workspace, load_config(root))

    assert not (root / "CHANGELOG.md").exists()


def test_an_existing_changelog_is_left_alone(tmp_path: Path) -> None:
    root = _lib_root(tmp_path)
    (root / "CHANGELOG.md").write_text("# Changelog\n\nmine\n", encoding="utf-8")
    workspace = _workspace(tmp_path)
    shutil.rmtree(workspace / "apps")
    reconcile_node(root, workspace, load_config(root))

    assert (root / "CHANGELOG.md").read_text(encoding="utf-8") == (
        "# Changelog\n\nmine\n"
    )


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_pins_pnpm_in_package_json(tmp_path: Path, lib: bool) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    package = DocumentUtils.read(root / "package.json")
    assert package["packageManager"] == "pnpm@12.15.0"
    assert package["name"] == "@demo/source"


@pytest.mark.parametrize("lib", [True, False])
def test_neither_pin_is_a_managed_artifact(tmp_path: Path, lib: bool) -> None:
    _, config = _reconciled(tmp_path, lib=lib)

    keys = [a.key for a in render(config)]
    assert not any(k.endswith((".nvmrc", "package.json")) for k in keys)


@pytest.mark.parametrize("lib", [True, False])
def test_scaffold_node_pins_pnpm_before_the_last_lockfile_write(
    tmp_path: Path, lib: bool
) -> None:
    root = _lib_root(tmp_path) if lib else _root(tmp_path)
    raw = tmp_path / "frontend"
    raw.mkdir()
    workspace = raw / "workspace"
    seen: dict[str, object] = {}

    def run(name: str, *args: str, **kwargs: object) -> None:
        if name in ("nx-remove-app", "ngkit-core"):
            seen["package"] = DocumentUtils.read(workspace / "package.json")

    workspace.mkdir()
    (workspace / "package.json").write_text("{}\n", encoding="utf-8")
    with mock.patch(
        "rn_forge.commons.runtime.subprocess.Process.execute", side_effect=run
    ):
        scaffold_node(raw, load_config(root))

    assert seen["package"] == {"packageManager": "pnpm@12.15.0"}


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_keeps_empty_libs_and_apps_for_node_lib_only(
    tmp_path: Path, lib: bool
) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    for directory in ("libs", "apps"):
        keep = root / directory / ".gitkeep"
        assert keep.is_file() == lib, directory
        if lib:
            assert keep.read_text(encoding="utf-8") == ""


def test_reconcile_node_folds_the_workspace_and_writes_nvmrc(
    tmp_path: Path,
) -> None:
    root = _lib_root(tmp_path)
    workspace = _workspace(tmp_path)
    shutil.rmtree(workspace / "apps")
    config = load_config(root)

    reconcile_node(root, workspace, config)

    assert (root / "nx.json").is_file()
    assert not (root / "workspace").exists()
    assert not (root / "apps" / "web").exists()
    assert (root / ".nvmrc").read_text(encoding="utf-8") == "24\n"
    assert not any(a.key.endswith(".nvmrc") for a in render(config))


def test_reconcile_node_writes_no_angular_starter(tmp_path: Path) -> None:
    root = _lib_root(tmp_path)
    workspace = _workspace(tmp_path)
    config = load_config(root)
    project = workspace / "apps" / "web" / "project.json"
    before = project.read_bytes()

    reconcile_node(root, workspace, config)

    assert not (root / "apps" / "web" / "proxy.conf.mjs").exists()
    assert (root / "apps" / "web" / "project.json").read_bytes() == before


def test_root_pyproject_is_bare_with_docs_tooling(tmp_path: Path) -> None:
    root = _lib_root(tmp_path)
    config = load_config(root)

    document = DocumentUtils.read(root / "pyproject.toml")
    assert "build-system" not in document
    assert not (root / "src").exists()
    assert not (root / "tests").exists()
    assert not (root / ".importlinter").exists()
    assert "mkdocs-material>=9.6" in document["dependency-groups"]["docs"]
    assert "mdformat" in " ".join(document["dependency-groups"]["docs"])


def test_coverage_v8_installs_after_the_app_and_before_the_install(
    tmp_path: Path,
) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    with mock.patch("rn_forge.commons.runtime.subprocess.Process.execute") as run:
        scaffold_angular(raw)

    names = [c.args[0] for c in run.call_args_list]
    assert names.index("nx-angular-app") < names.index("coverage-v8")
    assert names.index("coverage-v8") < names.index("nx-install")
    call = run.call_args_list[names.index("coverage-v8")]
    assert call.args == (
        "coverage-v8",
        "pnpm",
        "add",
        "-D",
        "@vitest/coverage-v8@^4.0.8",
    )
    assert call.kwargs["cwd"] == str(raw / "workspace")


def test_vitest_coverage_names_the_pinned_package() -> None:
    assert VITEST_COVERAGE == "@vitest/coverage-v8@^4.0.8"


_COVERAGE_OPTIONS = {"coverage": True, "coverageReporters": ["text-summary", "lcov"]}


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_turns_coverage_on_in_nx_json(tmp_path: Path, lib: bool) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    defaults = DocumentUtils.read(root / "nx.json")["targetDefaults"]
    for executor in ("@angular/build:unit-test", "@nx/angular:unit-test"):
        assert defaults[executor]["options"] == _COVERAGE_OPTIONS
    assert defaults["@nx/angular:unit-test"]["cache"] is True
    assert defaults["@nx/angular:unit-test"]["inputs"] == ["default", "^production"]


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_keeps_what_nx_json_already_holds(
    tmp_path: Path, lib: bool
) -> None:
    root = _lib_root(tmp_path) if lib else _root(tmp_path)
    workspace = _workspace(tmp_path)
    if lib:
        shutil.rmtree(workspace / "apps")
    nx = DocumentUtils.read(workspace / "nx.json")
    nx["targetDefaults"]["@angular/build:unit-test"]["options"] = {
        "watch": False,
        "coverage": False,
    }
    DocumentUtils.write(workspace / "nx.json", nx)

    reconcile_node(root, workspace, load_config(root))

    defaults = DocumentUtils.read(root / "nx.json")["targetDefaults"]
    assert defaults["@angular/build:unit-test"]["options"] == {
        "watch": False,
        **_COVERAGE_OPTIONS,
    }
    assert defaults["@angular/build:unit-test"]["cache"] is True
    assert DocumentUtils.read(root / "nx.json")["plugins"][0]["plugin"] == (
        "@nx/eslint/plugin"
    )
    assert DocumentUtils.read(root / "nx.json")["analytics"] is False


_NODE_MAJOR_INPUT = {"runtime": "node -p \"process.versions.node.split('.')[0]\""}


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_makes_the_node_major_an_input(
    tmp_path: Path, lib: bool
) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    inputs = DocumentUtils.read(root / "nx.json")["namedInputs"]
    assert inputs["sharedGlobals"] == [_NODE_MAJOR_INPUT]
    assert "sharedGlobals" in inputs["default"]


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_keeps_the_shared_inputs_nx_json_already_holds(
    tmp_path: Path, lib: bool
) -> None:
    root = _lib_root(tmp_path) if lib else _root(tmp_path)
    workspace = _workspace(tmp_path)
    if lib:
        shutil.rmtree(workspace / "apps")
    nx = DocumentUtils.read(workspace / "nx.json")
    nx["namedInputs"]["sharedGlobals"] = ["{workspaceRoot}/x"]
    DocumentUtils.write(workspace / "nx.json", nx)

    reconcile_node(root, workspace, load_config(root))

    inputs = DocumentUtils.read(root / "nx.json")["namedInputs"]
    assert inputs["sharedGlobals"] == ["{workspaceRoot}/x", _NODE_MAJOR_INPUT]


RELEASE = {
    "projects": ["tag:publishable"],
    "version": {
        "preVersionCommand": "pnpm exec nx run-many -t build patch-package-exports -p tag:publishable",
        "adjustSemverBumpsForZeroMajorVersion": False,
    },
    "changelog": {"workspaceChangelog": {"createRelease": False}},
}
PACK_DEFAULTS = {
    "pack": {
        "executor": "nx:run-commands",
        "dependsOn": ["build"],
        "options": {
            "cwd": "{workspaceRoot}",
            "command": "task ci:dist:resolve -- dist/{projectRoot} && mkdir -p dist/tarballs && npm pack ./dist/{projectRoot} --pack-destination dist/tarballs",
        },
    },
    "verify-dist": {
        "executor": "nx:run-commands",
        "dependsOn": ["pack"],
        "cache": False,
        "options": {
            "cwd": "{workspaceRoot}",
            "command": "task ci:dist:verify -- dist/{projectRoot}",
        },
    },
    "verify-consumer": {
        "executor": "nx:run-commands",
        "dependsOn": ["pack"],
        "cache": False,
        "options": {
            "cwd": "{workspaceRoot}",
            "command": "task ci:consumer -- {projectRoot}",
        },
    },
}


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_declares_the_release_block(tmp_path: Path, lib: bool) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    assert DocumentUtils.read(root / "nx.json")["release"] == RELEASE


RELEASE_INDEPENDENT = {
    "projects": ["tag:publishable"],
    "projectsRelationship": "independent",
    "releaseTag": {"pattern": "{projectName}-v{version}"},
    "version": RELEASE["version"],
    "changelog": {"projectChangelogs": {"createRelease": False}},
}


def test_an_independent_lib_seeds_the_independent_release_block(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    config_path = root / ".rn-forge" / "kiln" / "config.toml"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(
        LIB_CONFIG + '\n[archetype.node-lib]\nrelease_group = "independent"\n',
        encoding="utf-8",
    )
    scaffold(root, load_config(root))
    workspace = _workspace(tmp_path)
    shutil.rmtree(workspace / "apps")
    reconcile_node(root, workspace, load_config(root))

    assert DocumentUtils.read(root / "nx.json")["release"] == RELEASE_INDEPENDENT


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_declares_pack_and_verify_dist(
    tmp_path: Path, lib: bool
) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    defaults = DocumentUtils.read(root / "nx.json")["targetDefaults"]
    assert defaults["pack"] == PACK_DEFAULTS["pack"]
    assert defaults["verify-dist"] == PACK_DEFAULTS["verify-dist"]


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_node_keeps_a_release_nx_json_already_holds(
    tmp_path: Path, lib: bool
) -> None:
    root = _lib_root(tmp_path) if lib else _root(tmp_path)
    workspace = _workspace(tmp_path)
    if lib:
        shutil.rmtree(workspace / "apps")
    mine = {"projects": ["tag:mine"]}
    nx = DocumentUtils.read(workspace / "nx.json")
    nx["release"] = mine
    nx["targetDefaults"]["pack"] = {"cache": False}
    nx["targetDefaults"]["verify-dist"] = {"cache": True}
    nx["targetDefaults"]["verify-consumer"] = {"cache": True}
    DocumentUtils.write(workspace / "nx.json", nx)

    reconcile_node(root, workspace, load_config(root))

    written = DocumentUtils.read(root / "nx.json")
    assert written["release"] == mine
    assert written["targetDefaults"]["pack"] == {"cache": False}
    assert written["targetDefaults"]["verify-dist"] == {"cache": True}
    assert written["targetDefaults"]["verify-consumer"] == {"cache": True}


def test_pack_and_verify_call_the_ci_dist_tasks() -> None:
    assert PACK_DEFAULTS["pack"]["options"]["command"] == (
        "task ci:dist:resolve -- dist/{projectRoot} && mkdir -p dist/tarballs"
        " && npm pack ./dist/{projectRoot} --pack-destination dist/tarballs"
    )
    assert PACK_DEFAULTS["verify-dist"]["options"]["command"] == (
        "task ci:dist:verify -- dist/{projectRoot}"
    )
    assert _RELEASE_TARGET_DEFAULTS == PACK_DEFAULTS


def test_nx_json_is_identical_in_both_cells(tmp_path: Path) -> None:
    lib, _ = _reconciled(tmp_path / "lib", lib=True)
    app, _ = _reconciled(tmp_path / "app", lib=False)

    assert (lib / "nx.json").read_bytes() == (app / "nx.json").read_bytes()


def _version_tuple(spec: str) -> tuple[int, ...]:
    return tuple(int(part) for part in spec.lstrip("~^").split("."))


def test_nx_version_is_pinned() -> None:
    assert angular.NX_VERSION == "24.0.4"


def test_fixture_matches_the_pin() -> None:
    package = json.loads((FIXTURE / "package.json").read_text(encoding="utf-8"))
    deps = {**package["dependencies"], **package["devDependencies"]}
    assert deps["nx"] == angular.NX_VERSION
    assert _version_tuple(deps["@angular/router"])[:2] >= (22, 2)
    lock = (FIXTURE / "pnpm-lock.yaml").read_text(encoding="utf-8")
    resolved = re.findall(r"^  '@angular/router@(\d+\.\d+\.\d+)':", lock, re.M)
    assert resolved
    assert all(_version_tuple(v) >= (22, 2, 1) for v in resolved)


def test_command_md_names_the_pin() -> None:
    text = (FIXTURE / "COMMAND.md").read_text(encoding="utf-8")
    assert angular.NX_VERSION in text.split("\n\n")[1]


@pytest.mark.parametrize("lib", [True, False])
def test_reconcile_names_the_package_after_the_repository(
    tmp_path: Path, lib: bool
) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    assert DocumentUtils.read(root / "package.json")["name"] == "@demo/source"


@pytest.mark.parametrize("lib", [True, False])
def test_the_rest_of_package_json_is_unchanged(tmp_path: Path, lib: bool) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)

    expected = json.loads((FIXTURE / "package.json").read_text(encoding="utf-8"))
    expected["name"] = "@demo/source"
    expected["packageManager"] = "pnpm@12.15.0"
    assert DocumentUtils.read(root / "package.json") == expected


def test_scaffold_command_is_unchanged(tmp_path: Path) -> None:
    root = _lib_root(tmp_path)
    raw = tmp_path / "frontend"
    raw.mkdir()

    workspace, calls = _scaffold_calls(root, raw)

    create = next(c for c in calls if c.args[0] == "nx-workspace")
    assert create.args[4] == "workspace"
    assert create.args[3].startswith("create-nx-workspace@")
    assert workspace == raw / "workspace"


@pytest.mark.parametrize("lib", [True, False])
def test_verify_consumer_default_is_written(tmp_path: Path, lib: bool) -> None:
    root, _ = _reconciled(tmp_path, lib=lib)
    written = DocumentUtils.read(root / "nx.json")
    assert written["targetDefaults"]["verify-consumer"] == {
        "executor": "nx:run-commands",
        "dependsOn": ["pack"],
        "cache": False,
        "options": {
            "cwd": "{workspaceRoot}",
            "command": "task ci:consumer -- {projectRoot}",
        },
    }


def _django_root(tmp_path: Path) -> Path:
    root = tmp_path / "django"
    write_config(
        root,
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        backend="django",
        frontend="angular",
    )
    return root


def test_web_app_adds_the_client_generator_after_ngkit(tmp_path: Path) -> None:
    root = _root(tmp_path)
    raw = tmp_path / "frontend"
    raw.mkdir()

    _, calls = _scaffold_calls(root, raw)

    assert [c.args[0] for c in calls][-2:] == ["ngkit-core", "openapi-ts"]
    assert "@hey-api/openapi-ts@0.99.0" in calls[-1].args

    django_raw = tmp_path / "django-frontend"
    django_raw.mkdir()
    _, django_calls = _scaffold_calls(_django_root(tmp_path), django_raw)
    assert [c.args[0] for c in django_calls] == [*_SHARED_STEPS, "ngkit-core"]


def test_reconcile_ignores_the_generated_client_in_eslint(tmp_path: Path) -> None:
    root, _ = _reconciled(tmp_path, lib=False)

    text = (root / "eslint.config.mjs").read_text(encoding="utf-8")
    anchor = "export default [\n  { ignores: ['**/src/app/api/client'] },"
    assert text.count(anchor) == 1
    assert text.count("export default [") == 1


def test_reconcile_refuses_an_eslint_config_without_the_anchor(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path)
    workspace = _workspace(tmp_path)
    config_file = workspace / "eslint.config.mjs"
    config_file.write_text(
        config_file.read_text(encoding="utf-8").replace(
            "export default [", "const x = ["
        ),
        encoding="utf-8",
    )

    with pytest.raises(AppException, match="eslint.config.mjs"):
        reconcile_node(root, workspace, load_config(root))


def test_generate_client_runs_the_client_task(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    with mock.patch("rn_forge.kiln.modules.node.scaffold.run") as run:
        generate_client(workspace, load_config(_root(tmp_path)))

    run.assert_called_once()
    assert run.call_args.args == ("web-client", "task", "web:client")
    assert run.call_args.kwargs["cwd"] == workspace

    with mock.patch("rn_forge.kiln.modules.node.scaffold.run") as run:
        generate_client(workspace, load_config(_django_root(tmp_path)))
    run.assert_not_called()
