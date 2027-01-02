"""The frontend scaffolder, and reconciling its output into the repo.

`scaffold_node` runs the selected frontend's generator (Angular for
`node-lib`, which has none) into a scratch directory, and `reconcile_node`
folds what it wrote into the repo at `config.web_dir`. Every file the
generator writes is repo-owned; kiln adds only the seeded Angular starter
under `web_dir`, the `serve` proxy wiring in `project.json`, and deletes Nx's
`nx-welcome.ts`.

A `--frontend` other than `angular` is rejected before any subprocess runs.
"""

from __future__ import annotations

import copy
import re
import shutil
from pathlib import Path
from typing import Any, cast

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils

from rn_forge.kiln.config import (
    KilnConfig,
    backend_row,
    frontend_row,
    release_group,
    web_settings,
)
from rn_forge.kiln.modules.core import gitignore
from rn_forge.kiln.modules.core.process import run
from rn_forge.kiln.modules.node import starter
from rn_forge.kiln.modules.node.angular import (
    OPENAPI_TS,
    PRETTIER_VERSION,
    SCAFFOLD_APP_DIR,
    add_ngkit,
    remove_scaffold_app,
    scaffold_angular,
    scaffold_env,
)
from rn_forge.kiln.modules.node.frontends import FRONTENDS

__all__ = ["format_node", "generate_client", "reconcile_node", "scaffold_node"]

NODE_MAJOR = 24
"""The Node major `.nvmrc` pins in every node repository."""
PNPM_VERSION = "12.15.0"
"""The pnpm version `packageManager` pins; `pnpm/action-setup` fails without it."""
_NVMRC = ".nvmrc"
_UNIT_TEST_EXECUTORS = ("@angular/build:unit-test", "@nx/angular:unit-test")
_COVERAGE_OPTIONS = {"coverage": True, "coverageReporters": ["text-summary", "lcov"]}
_NODE_MAJOR_INPUT = {"runtime": "node -p \"process.versions.node.split('.')[0]\""}
"""An Nx input: a result stored under one Node major is not used under another."""
_RELEASE = {
    "projects": ["tag:publishable"],
    "version": {
        "preVersionCommand": "pnpm exec nx run-many -t build patch-package-exports -p tag:publishable",
        "adjustSemverBumpsForZeroMajorVersion": False,
    },
    "changelog": {"workspaceChangelog": {"createRelease": False}},
}
"""`nx.json`'s `release` block: the projects tagged `publishable` release."""
_RELEASE_INDEPENDENT = {
    "projects": ["tag:publishable"],
    "projectsRelationship": "independent",
    "releaseTag": {"pattern": "{projectName}-v{version}"},
    "version": _RELEASE["version"],
    "changelog": {"projectChangelogs": {"createRelease": False}},
}
"""`nx.json`'s `release` block when each publishable project releases on its own."""
_RELEASE_TARGET_DEFAULTS = {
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
"""`nx.json` `targetDefaults` for the `pack`, `verify-dist` and `verify-consumer` targets."""

_ESLINT_ANCHOR = "export default ["
_ESLINT_IGNORE = "  { ignores: ['**/src/app/api/client'] },"
"""Nx runs ESLint from the app's directory, so the glob is relative."""

_EXCLUDED_TOP_LEVEL = {".git", "node_modules", ".nx"}

_DROPPED = {".editorconfig", "README.md"}
"""Scaffolder-written root files kiln writes its own copy of right after
reconcile. `core` renders `.editorconfig` for every archetype, with no earlier
scaffold step to reconcile against: moving the scaffolder's copy into root
would only have `apply` reject it as an unapproved conflict. `README.md` is
seeded by `instructions` only when absent, so the scaffolder's copy (Nx's
stock README, not mdformat-clean) would otherwise replace kiln's body. Both
still count as conflicts when root already holds them."""


def scaffold_node(raw: Path, config: KilnConfig) -> Path | None:
    """Run the selected frontend's generator into *raw*; return its workspace.

    Returns `None` unless the archetype is `python-web-app` or `node-lib`. Both
    get the Angular workspace with its application; a `node-lib` then has the
    application removed, and a `python-web-app` has `@rn-forge/ng` added. A
    `node-lib` has no `frontend` and always uses Angular. The output is raw:
    `reconcile_node` folds it into the repo, leaving it untouched.

    Raises:
        AppException: the frontend has no scaffolder, a scaffold command is
            not on `PATH`, or `pnpm install` fails after builds are approved.
    """
    if "node" not in config.manifest.stack:
        return None

    lib = config.manifest.layout == "node"
    backend = backend_row(config)
    frontend = frontend_row(config)
    if frontend is not None and not frontend.scaffold:
        raise AppException(
            "no scaffolder for frontend {!r}; kiln implements {}",
            frontend.name,
            ", ".join(row.name for row in FRONTENDS.values() if row.scaffold),
        )
    workspace = scaffold_angular(raw)
    # pnpm records `packageManagerDependencies` only if this is set when it next
    # writes the lockfile; without that entry `--frozen-lockfile` fails.
    _pin_package_manager(workspace / "package.json")
    if lib:
        remove_scaffold_app(workspace)
    else:
        add_ngkit(workspace)
        if backend is not None and backend.client:
            run(
                "openapi-ts",
                "pnpm",
                "add",
                "-D",
                OPENAPI_TS,
                cwd=workspace,
                env=scaffold_env(),
            )
    return workspace


def reconcile_node(root: Path, workspace: Path, config: KilnConfig) -> None:
    """Fold *workspace* (a finished frontend scaffold) into *root*.

    Reads *workspace*, which is left untouched, and `config`'s `name`,
    `archetype` and `web_dir`. Writes into *root*:

    - every top-level entry of *workspace* except `.git`, `node_modules`, `.nx`
      and `_DROPPED`'s files; a directory both hold merges, and the
      scaffolder's `.gitignore` body is appended to `root/.gitignore` after
      uv's;
    - `.nvmrc`, the root `package.json`'s `packageManager` and `name`, and
      `nx.json`'s coverage settings, Node version input and `release`
      block;
    - for a `node-lib`, empty `libs/.gitkeep` and `apps/.gitkeep`, and nothing
      else;
    - otherwise the application directory renamed to `config.web_dir` with its
      path references rewritten, and the Angular starter's files under it.

    Raises:
        AppException: a file *workspace* would move already exists at that
            same path under *root*, naming it.
    """
    _fold_workspace(root, workspace)
    _stamp_root(root, config)
    if config.manifest.layout == "node":
        # sonar-scanner fails on a sonar.sources folder that does not exist.
        for directory in ("libs", "apps"):
            (root / directory).mkdir(exist_ok=True)
            (root / directory / ".gitkeep").write_text("", encoding="utf-8")
        return
    _place_app(root, config)
    backend = backend_row(config)
    if backend is not None and backend.client:
        _ignore_generated_client(root)


def _fold_workspace(root: Path, workspace: Path) -> None:
    entries = [p for p in workspace.iterdir() if p.name not in _EXCLUDED_TOP_LEVEL]
    conflicts = [
        conflict
        for entry in entries
        if entry.name != gitignore.GITIGNORE
        for conflict in _conflicts(entry, root / entry.name)
    ]
    if conflicts:
        raise AppException(
            "frontend scaffold conflicts with existing root file(s): {}",
            ", ".join(sorted(conflicts)),
        )

    for entry in entries:
        if entry.name in _DROPPED:
            continue
        if entry.name == gitignore.GITIGNORE:
            gitignore.append(root, entry.read_text(encoding="utf-8"), "nx")
            continue
        _copy_or_merge(entry, root / entry.name)


def _stamp_root(root: Path, config: KilnConfig) -> None:
    (root / _NVMRC).write_text(f"{NODE_MAJOR}\n", encoding="utf-8")
    _pin_and_name_package(root / "package.json", config.name)
    _configure_nx(root, config)
    changelog = root / "CHANGELOG.md"
    if (
        config.manifest.layout == "node"
        and release_group(config) != "independent"
        and not changelog.exists()
    ):
        changelog.write_text("# Changelog\n\n## [Unreleased]\n", encoding="utf-8")


def _place_app(root: Path, config: KilnConfig) -> None:
    web_ui = web_settings(config)
    web_dir = (web_ui.web_dir if web_ui else None) or SCAFFOLD_APP_DIR
    if web_dir != SCAFFOLD_APP_DIR:
        shutil.move(str(root / SCAFFOLD_APP_DIR), str(root / web_dir))
        _rewrite_app_dir(root, web_dir)

    artifacts = starter.render(config, root)
    for artifact in artifacts:
        (root / artifact.path).write_text(artifact.content, encoding="utf-8")
    if artifacts:
        _wire_starter(root, web_dir)


def generate_client(workspace: Path, config: KilnConfig) -> None:
    """Run `task web:client` in *workspace* for a FastAPI `python-web-app`.

    Does nothing for any other archetype or backend.

    Raises:
        AppException: `task web:client` fails.
    """
    backend = backend_row(config)
    if config.manifest.frontend and backend is not None and backend.client:
        run("web-client", "task", "web:client", cwd=workspace, env=scaffold_env())


def format_node(workspace: Path) -> None:
    """Run Prettier over the finished *workspace*, so its scaffolded files are clean.

    Raises:
        AppException: `pnpm dlx prettier` fails.
    """
    run(
        "prettier-write",
        "pnpm",
        "dlx",
        f"prettier@{PRETTIER_VERSION}",
        "--write",
        ".",
        cwd=workspace,
        env=scaffold_env(),
    )


def _pin_package_manager(package_path: Path) -> None:
    package = DocumentUtils.read(package_path)
    package["packageManager"] = f"pnpm@{PNPM_VERSION}"
    DocumentUtils.write(package_path, package)


def _pin_and_name_package(package_path: Path, repository: str) -> None:
    package = DocumentUtils.read(package_path)
    package["packageManager"] = f"pnpm@{PNPM_VERSION}"
    package["name"] = f"@{repository}/source"
    DocumentUtils.write(package_path, package)


def _configure_nx(root: Path, config: KilnConfig) -> None:
    path = root / "nx.json"
    nx = DocumentUtils.read(path)
    shared = nx.setdefault("namedInputs", {}).setdefault("sharedGlobals", [])
    if _NODE_MAJOR_INPUT not in shared:
        shared.append(dict(_NODE_MAJOR_INPUT))
    defaults = nx.setdefault("targetDefaults", {})
    for executor in _UNIT_TEST_EXECUTORS:
        options = defaults.setdefault(executor, {}).setdefault("options", {})
        options.update(_COVERAGE_OPTIONS)
    # Only the library executor lacks Nx's own cache and inputs defaults.
    unit_test = defaults["@nx/angular:unit-test"]
    unit_test["cache"] = True
    unit_test["inputs"] = ["default", "^production"]
    independent = release_group(config) == "independent"
    release = _RELEASE_INDEPENDENT if independent else _RELEASE
    nx.setdefault("release", copy.deepcopy(release))
    for target, value in _RELEASE_TARGET_DEFAULTS.items():
        defaults.setdefault(target, copy.deepcopy(value))
    DocumentUtils.write(path, nx)


def _ignore_generated_client(root: Path) -> None:
    path = root / "eslint.config.mjs"
    text = path.read_text(encoding="utf-8")
    if text.count(_ESLINT_ANCHOR) != 1:
        raise AppException(
            "{} must hold {!r} exactly once to ignore the generated API client",
            path,
            _ESLINT_ANCHOR,
        )
    path.write_text(
        text.replace(_ESLINT_ANCHOR, f"{_ESLINT_ANCHOR}\n{_ESLINT_IGNORE}"),
        encoding="utf-8",
    )


def _wire_starter(root: Path, web_dir: str) -> None:
    project_path = root / web_dir / "project.json"
    project = DocumentUtils.read(project_path)
    serve = project.setdefault("targets", {}).setdefault("serve", {})
    serve.setdefault("options", {})["proxyConfig"] = f"{web_dir}/proxy.conf.mjs"
    DocumentUtils.write(project_path, project)
    (root / web_dir / "src" / "app" / "nx-welcome.ts").unlink(missing_ok=True)


def _conflicts(src: Path, dst: Path) -> list[str]:
    if not dst.exists():
        return []
    if src.is_dir() and dst.is_dir():
        return [
            c for child in src.iterdir() for c in _conflicts(child, dst / child.name)
        ]
    return [str(dst)]


def _copy_or_merge(src: Path, dst: Path) -> None:
    if src.is_dir() and not src.is_symlink():
        dst.mkdir(exist_ok=True)
        for child in src.iterdir():
            _copy_or_merge(child, dst / child.name)
        return
    shutil.copy2(src, dst, follow_symlinks=False)


_SCAFFOLD_PATH = re.compile(rf"(?<![\w.-]){re.escape(SCAFFOLD_APP_DIR)}(?![\w-])")


def _retarget(value: Any, web_dir: str) -> Any:
    """*value* with the scaffold directory, as a path component, renamed."""
    if isinstance(value, str):
        return _SCAFFOLD_PATH.sub(lambda _: web_dir, value)
    if isinstance(value, dict):
        mapping = cast("dict[str, Any]", value)
        return {key: _retarget(item, web_dir) for key, item in mapping.items()}
    if isinstance(value, list):
        return [_retarget(item, web_dir) for item in cast("list[Any]", value)]
    return value


def _rewrite_app_dir(root: Path, web_dir: str) -> None:
    project_path = root / web_dir / "project.json"
    project = _retarget(DocumentUtils.read(project_path), web_dir)
    project["sourceRoot"] = f"{web_dir}/src"
    project["root"] = web_dir
    DocumentUtils.write(project_path, project)

    tsconfig_path = root / "tsconfig.base.json"
    if not tsconfig_path.is_file():
        return
    tsconfig = DocumentUtils.read(tsconfig_path)
    paths = tsconfig.get("compilerOptions", {}).get("paths", {})
    old_prefix = f"{SCAFFOLD_APP_DIR}/"
    new_prefix = f"{web_dir}/"
    changed = False
    for key, values in paths.items():
        paths[key] = [
            new_prefix + v[len(old_prefix) :] if v.startswith(old_prefix) else v
            for v in values
        ]
        changed = changed or paths[key] != values
    if changed:
        DocumentUtils.write(tsconfig_path, tsconfig)
