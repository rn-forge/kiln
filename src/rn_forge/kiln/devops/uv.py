"""The uv workspace adapter: manifest reading and the `smoke` and `adapters` checks.

Members are those of the root `[tool.uv.workspace]`; a root `pyproject.toml` without
one is a workspace of one member, the root project. A member's internal
requirements are the members named in its dependencies, optional dependencies and
dependency groups. CI settings live in `[tool.workspace-ci]` tables: the root one
holds workspace-wide settings, a member's own holds that member's extra checks.
"""

from __future__ import annotations

import fnmatch
import tempfile
import tomllib
import zipfile
from email.parser import Parser
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from rn_forge.kiln.devops import proc
from rn_forge.kiln.devops.ci import (
    Package,
    Service,
    Smoke,
    Workspace,
    requirement_name,
)

TOOL = "workspace-ci"
TOOL_TABLE = f"tool.{TOOL}"
MANIFEST = "pyproject.toml"

IMPORT_SNIPPET = """
import importlib, runpy, sys
setup, *modules = sys.argv[1:]
if setup:
    runpy.run_path(setup)
for name in modules:
    importlib.import_module(name)
    print("imported", name)
"""


def read_manifest(directory: Path) -> dict[str, Any]:
    """Return `directory/pyproject.toml` as a table.

    Raises:
        OSError: When the file cannot be read.
        ValueError: When it is not UTF-8 or not TOML.
    """
    return _read_toml(directory / MANIFEST)


def _read_toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def locked_versions(lock: Path) -> dict[str, list[str]]:
    """Return the locked versions of each package in a `uv.lock`, by canonical name.

    A package whose source is a local path, such as the repository's own, is left
    out: no newer version of it can be locked.

    Raises:
        OSError: When the file cannot be read.
        ValueError: When it is not UTF-8 or not TOML.
    """
    found: dict[str, list[str]] = {}
    for package in _read_toml(lock).get("package", []):
        source = package.get("source", {})
        if source.keys() & {"editable", "virtual", "directory", "path"}:
            continue
        if "version" in package:
            name = canonicalize_name(package["name"])
            found.setdefault(name, []).append(package["version"])
    return found


def find_root(start: Path) -> Path:
    """Return the nearest directory at or above `start` whose `pyproject.toml`
    declares `[tool.uv.workspace]`, else the nearest one with a `pyproject.toml`
    (a single-package repository).

    Raises:
        FileNotFoundError: When there is neither.
    """
    directories = (start, *start.parents)
    for directory in directories:
        manifest = directory / MANIFEST
        if manifest.is_file() and "workspace" in read_manifest(directory).get(
            "tool", {}
        ).get("uv", {}):
            return directory
    for directory in directories:
        if (directory / MANIFEST).is_file():
            return directory
    raise FileNotFoundError(f"no uv workspace or pyproject.toml at or above {start}")


def _module(path: Path, tool: dict[str, Any], name: str) -> str:
    """Return a project's import name: the declared `module-name`, else the one
    package under `src/`, else the project name as an identifier."""
    declared = tool.get("uv", {}).get("build-backend", {}).get("module-name")
    if declared:
        return str(declared)
    source = path / "src"
    found = (
        sorted(p.name for p in source.iterdir() if (p / "__init__.py").is_file())
        if source.is_dir()
        else []
    )
    return found[0] if len(found) == 1 else name.replace("-", "_")


def _services(package: str, ci: dict[str, Any]) -> tuple[Service, ...]:
    """Read a member's `integration` tables.

    Raises:
        ValueError: When the member declares a removed `postgres` or `redis`
            table, a service without an `image`, or a `health-wait` below 1.
    """
    for old in ("postgres", "redis"):
        if old in ci:
            raise ValueError(
                f"{package}: [{TOOL_TABLE}.{old}] was replaced by "
                f"[{TOOL_TABLE}.integration.{old}]"
            )
    services: list[Service] = []
    for name, table in ci.get("integration", {}).items():
        if "image" not in table:
            raise ValueError(
                f"{package}: [{TOOL_TABLE}.integration.{name}] needs an image"
            )
        wait = table.get("health-wait", 120)
        if not isinstance(wait, int) or wait < 1:
            raise ValueError(
                f"{package}: [{TOOL_TABLE}.integration.{name}] health-wait "
                "must be a whole number of seconds, 1 or more"
            )
        services.append(
            Service(
                name=name,
                image=table["image"],
                ports=tuple(table.get("ports", ())),
                health_cmd=table.get("health-cmd", ""),
                env=dict(table.get("env", {})),
                expose=dict(table.get("expose", {})),
                command=tuple(table.get("command", ())),
                volumes=tuple(table.get("volumes", ())),
                pytest_args=tuple(table.get("pytest-args", ())),
                health_wait=wait,
            )
        )
    return tuple(services)


def load_workspace(root: Path) -> Workspace:
    """Read the uv workspace at `root` into the core's graph.

    Raises:
        ValueError: When a member declares a removed or incomplete service table.
    """
    manifest: dict[str, Any] = read_manifest(root)
    workspace: dict[str, Any] | None = (
        manifest.get("tool", {}).get("uv", {}).get("workspace")
    )
    excluded: list[str] = (workspace or {}).get("exclude", [])
    dirs = (
        sorted(
            {
                path.parent
                for pattern in workspace["members"]
                for path in root.glob(f"{pattern}/{MANIFEST}")
                if not any(
                    fnmatch.fnmatch(path.parent.relative_to(root).as_posix(), x)
                    for x in excluded
                )
            }
        )
        if workspace is not None
        else [root]
    )
    manifests = {
        path: member for path in dirs if "project" in (member := read_manifest(path))
    }
    names = {canonicalize_name(m["project"]["name"]) for m in manifests.values()}
    packages: dict[str, Package] = {}
    for path, member in manifests.items():
        project = member["project"]
        tool = member.get("tool", {})
        requirements: list[str] = list(project.get("dependencies", []))
        for extra in project.get("optional-dependencies", {}).values():
            requirements += extra
        release_requirements = list(requirements)
        for group in member.get("dependency-groups", {}).values():
            requirements += [item for item in group if isinstance(item, str)]
        name = canonicalize_name(project["name"])
        ci = tool.get(TOOL, {})
        smoke = ci.get("smoke")
        packages[name] = Package(
            name=name,
            dir=path.relative_to(root).as_posix(),
            module=_module(path, tool, name),
            requires={r for r in map(requirement_name, requirements) if r in names}
            - {name},
            release_requires={
                r for r in map(requirement_name, release_requirements) if r in names
            }
            - {name},
            services=_services(name, ci),
            smoke=(
                Smoke(
                    modules=smoke.get("modules", []),
                    extras=smoke.get("extras", {}),
                    setup=smoke.get("setup", ""),
                )
                if smoke is not None
                else None
            ),
            adapters=ci.get("adapters"),
            release_requirements=tuple(release_requirements),
        )
    settings = manifest.get("tool", {}).get(TOOL, {})
    return Workspace(
        root=root,
        packages=packages,
        pytest_args=settings.get("pytest-args", []),
        suites=settings.get("suites", {}),
    )


def adapter_problems(
    package: Package, extras: set[str], modules: set[str]
) -> list[str]:
    """Return one message per problem with the adapters `package` declares.

    A declared adapter is a problem when it is repeated, when it is not in
    `modules`, or when it is not in `extras`.

    Args:
        package: The member; one that declares no adapters has no problems.
        extras: The names in the member's `[project.optional-dependencies]`.
        modules: The module and subpackage names found in the member's source
            directory.
    """
    problems: list[str] = []
    seen: set[str] = set()
    for name in package.adapters or []:
        if name in seen:
            problems.append(f"{package.name}: adapter {name} is declared twice")
            continue
        seen.add(name)
        if name not in modules:
            problems.append(f"{package.name}: adapter {name} has no module {name}")
        if name not in extras:
            problems.append(f"{package.name}: adapter {name} has no extra {name}")
    return problems


def check_adapters(workspace: Workspace) -> list[str]:
    """Return the problems `adapter_problems` finds across the workspace members
    that declare `adapters`."""
    problems: list[str] = []
    for package in workspace.packages.values():
        if package.adapters is None:
            continue
        member = workspace.root / package.dir
        manifest: dict[str, Any] = read_manifest(member)
        source = member / "src" / Path(*package.module.split("."))
        modules = {
            path.stem if path.is_file() else path.name
            for path in (source.iterdir() if source.is_dir() else ())
            if path.is_dir() or path.suffix == ".py"
        }
        extras = set(manifest["project"].get("optional-dependencies", {}))
        problems += adapter_problems(package, extras, modules)
    return problems


def _closure(packages: dict[str, Package], name: str, seen: set[str]) -> set[str]:
    for requirement in packages[name].requires - seen:
        seen.add(requirement)
        _closure(packages, requirement, seen)
    return seen


def _wheel_requires(wheel: Path) -> list[Requirement]:
    with zipfile.ZipFile(wheel) as archive:
        name = next(n for n in archive.namelist() if n.endswith(".dist-info/METADATA"))
        metadata = Parser().parsestr(archive.read(name).decode())
    return [Requirement(line) for line in metadata.get_all("Requires-Dist") or []]


def _active(req: Requirement, extras: set[str]) -> bool:
    return req.marker is None or any(
        req.marker.evaluate({"extra": e}) for e in ("", *extras)
    )


def _local_extras(
    wheels: dict[str, Path], package: str, extra: str
) -> dict[str, set[str]]:
    """Return which extras each local wheel is asked for, starting from `package`."""
    local: dict[str, set[str]] = {}
    pending: list[tuple[str, set[str]]] = [(package, {extra} if extra else set())]
    while pending:
        name, extras = pending.pop()
        if name in local and extras <= local[name]:
            continue
        local[name] = local.get(name, set()) | extras
        pending += [
            (canonicalize_name(req.name), set(req.extras))
            for req in _wheel_requires(wheels[name])
            if canonicalize_name(req.name) in wheels
            and canonicalize_name(req.name) != name
            and _active(req, local[name])
        ]
    return local


def _external_requirements(
    wheels: dict[str, Path], local: dict[str, set[str]]
) -> set[str]:
    external: set[str] = set()
    for name, extras in local.items():
        for req in _wheel_requires(wheels[name]):
            if canonicalize_name(req.name) not in wheels and _active(req, extras):
                req.marker = None
                external.add(str(req))
    return external


def smoke(workspace: Workspace, package_name: str, extra: str) -> int:
    """Install `package_name` with only `extra` from wheels built from this checkout
    into a clean venv, then import the modules its `[tool.workspace-ci.smoke]` lists,
    or the package's own module when it declares none.

    The install uses exactly what the wheels declare, so an extra that omits a
    dependency another extra brings fails here. An empty `extra` installs the
    package with no extra.

    Returns:
        The exit status of the import step.
    """
    root, packages = workspace.root, workspace.packages
    package = packages[canonicalize_name(package_name)]
    config = package.smoke or Smoke()
    modules = [
        *(config.modules if package.smoke else [package.module]),
        *(config.extras[extra] if extra else []),
    ]

    with tempfile.TemporaryDirectory() as tmp:
        dist = Path(tmp) / "dist"
        for name in sorted(_closure(packages, package.name, {package.name})):
            proc.run(
                [
                    "uv",
                    "build",
                    "-q",
                    "--package",
                    name,
                    "--wheel",
                    "--out-dir",
                    str(dist),
                ],
                cwd=root,
                check=True,
            )
        wheels: dict[str, Path] = {
            canonicalize_name(w.name.split("-")[0]): w for w in dist.glob("*.whl")
        }
        local = _local_extras(wheels, package.name, extra)
        external = _external_requirements(wheels, local)
        print(f"extra={extra or '(none)'} local={local}")

        venv = Path(tmp) / "venv"
        python = venv / "bin" / "python"
        proc.run(["uv", "venv", "-q", str(venv)], cwd=root, check=True)
        install = ["uv", "pip", "install", "-q", "--python", str(python)]
        # Local wheels go in without deps, so their git-pinned siblings are never
        # fetched; everything else they declare is in `external`.
        if external:
            proc.run([*install, *sorted(external)], check=True)
        proc.run([*install, "--no-deps", *(str(wheels[n]) for n in local)], check=True)
        setup = str(root / package.dir / config.setup) if config.setup else ""
        return proc.run([str(python), "-c", IMPORT_SNIPPET, setup, *modules]).returncode
