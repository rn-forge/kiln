"""The CI core: the member graph, change selection, check matrices and release gating.

The core knows neither a CI platform nor a package manager. An adapter fills a
`Workspace` from the repository's own manifests and formats the `plan` outputs
for its platform.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def unscoped(path: str) -> bool:
    """Return whether `path` is documentation: `docs/`, `mkdocs.yml` or top-level Markdown."""
    return (
        path.startswith("docs/")
        or path == "mkdocs.yml"
        or (path.endswith(".md") and "/" not in path)
    )


def docs_only(changed: list[str], roots: list[str]) -> bool:
    """Return whether files changed and each is documentation relative to its longest containing project root."""
    return bool(changed) and all(_unscoped_in_project(path, roots) for path in changed)


def _unscoped_in_project(path: str, roots: list[str]) -> bool:
    owners = [root for root in roots if root != "." and path.startswith(root + "/")]
    if not owners:
        return unscoped(path)
    root = max(owners, key=len)
    return unscoped(path[len(root) + 1 :])


def requirement_name(requirement: str) -> str:
    """Return the normalized package name of a requirement string."""
    return canonicalize_name(Requirement(requirement).name)


@dataclass
class Smoke:
    """A package's smoke-test declaration.

    Attributes:
        modules: Modules imported in every smoke run.
        extras: Modules imported for each extra, keyed by extra name.
        setup: A script, relative to the package directory, run before the imports.
    """

    modules: list[str] = field(default_factory=list[str])
    extras: dict[str, list[str]] = field(default_factory=dict[str, list[str]])
    setup: str = ""


@dataclass(frozen=True)
class Service:
    """A service container a package's integration tests run against.

    Attributes:
        name: The service's name, as declared under `integration`.
        image: The container image.
        ports: Port mappings, each `host:container`.
        health_cmd: The container's health command; empty when it has none.
        env: Variables set in the container.
        expose: Variables set in the environment of the package's tests.
        command: Arguments appended after the image.
        volumes: Bind mounts, each `src:dst[:ro]`; `src` is relative to the package directory.
        pytest_args: Arguments added to the pytest run of the services' legs.
        health_wait: The longest, in seconds, the leg waits for the service to become ready.
    """

    name: str
    image: str
    ports: tuple[str, ...] = ()
    health_cmd: str = ""
    env: dict[str, str] = field(default_factory=dict[str, str])
    expose: dict[str, str] = field(default_factory=dict[str, str])
    command: tuple[str, ...] = ()
    volumes: tuple[str, ...] = ()
    pytest_args: tuple[str, ...] = ()
    health_wait: int = 120


@dataclass
class Package:
    """A workspace member.

    Attributes:
        name: Normalized project name.
        dir: Directory relative to the repository root, with `/` separators.
        module: Import name of the package.
        requires: Names of the workspace members this package requires, through
            dependencies, optional dependencies or dependency groups.
        release_requires: Names of the workspace members this package requires
            through dependencies or optional dependencies only. Release order and
            release gating follow these.
        services: The service containers the package's integration tests need.
        smoke: The smoke-test declaration, or `None` when the package declares none.
        adapters: Names of the package's adapters, or `None` when it declares none.
        release_requirements: The raw requirement strings of its dependencies and
            optional dependencies.
    """

    name: str
    dir: str
    module: str
    requires: set[str] = field(default_factory=lambda: set[str]())
    release_requires: set[str] = field(default_factory=lambda: set[str]())
    services: tuple[Service, ...] = ()
    smoke: Smoke | None = None
    adapters: list[str] | None = None
    release_requirements: tuple[str, ...] = ()

    def checks(self) -> list[dict[str, str]]:
        """Every check that must pass before this package may be released.

        The empty-extra smoke check is listed whether or not `smoke` is set.
        """
        checks = [{"kind": "test", "marker": f"{self.name}.test"}]
        if self.services:
            checks.append({"kind": "integration", "marker": f"{self.name}.integration"})
        checks.append({"kind": "smoke", "extra": "", "marker": f"{self.name}.smoke"})
        if self.smoke is not None:
            checks += [
                {
                    "kind": "smoke",
                    "extra": extra,
                    "marker": f"{self.name}.smoke-{extra}",
                }
                for extra in self.smoke.extras
            ]
        return checks


@dataclass
class Workspace:
    """A repository root, its members and its workspace-wide CI settings.

    Attributes:
        root: The repository root.
        packages: The members, keyed by normalized name.
        pytest_args: Arguments added to every package's pytest run.
        suites: Workspace-wide pytest runs, keyed by suite name.
    """

    root: Path
    packages: dict[str, Package]
    pytest_args: list[str] = field(default_factory=list[str])
    suites: dict[str, list[str]] = field(default_factory=dict[str, list[str]])


@dataclass(frozen=True)
class Release:
    """A member released at `HEAD`.

    Attributes:
        name: Normalized project name.
        dir: Directory relative to the repository root.
        module: Import name of the package.
        version: The released version.
        tag: The release tag.
    """

    name: str
    dir: str
    module: str
    version: str
    tag: str


def release_order(packages: dict[str, Package], names: set[str]) -> list[str]:
    """Return `names` with every package after its release requirements.

    Raises:
        ValueError: When the release requirements of `names` form a cycle.
    """
    order: list[str] = []
    pending = sorted(names)
    while pending:
        ready = [
            n
            for n in pending
            if not (packages[n].release_requires & names) - set(order)
        ]
        if not ready:
            raise ValueError(f"release requirements form a cycle among {pending}")
        order += ready
        pending = [n for n in pending if n not in ready]
    return order


def select(workspace: Workspace, changed: list[str] | None) -> set[str]:
    """Return the packages with changed files, plus every package that depends on one.

    A documentation file (see `unscoped`), at the root or at a member's root,
    selects nothing. `None` for `changed`, or any other change outside every
    package, selects all.
    """
    packages = workspace.packages
    if changed is None:
        return set(packages)
    selected: set[str] = set()
    for file in changed:
        member = next(
            (
                p
                for p in packages.values()
                if p.dir != "." and file.startswith(f"{p.dir}/")
            ),
            None,
        )
        if unscoped(file.removeprefix(f"{member.dir}/") if member else file):
            continue
        if member is None:
            # A single-package repository: the root project owns everything else.
            member = next((p for p in packages.values() if p.dir == "."), None)
        if member:
            selected.add(member.name)
        else:
            return set(packages)
    grew = True
    while grew:
        grew = False
        for package in packages.values():
            if package.name not in selected and package.requires & selected:
                selected.add(package.name)
                grew = True
    return selected


def plan(workspace: Workspace, changed: list[str] | None) -> dict[str, object]:
    """Return every job's matrix and package list for a run with `changed` files.

    Command-line values are shell-quoted strings. The keys are `release-order`,
    `packages`, `integration`, `smoke`, `suites`, `pytest-args` and `docs`.
    """
    packages, root = workspace.packages, workspace.root
    order = release_order(packages, select(workspace, changed))
    chosen = [packages[n] for n in order]
    return {
        "release-order": order,
        "packages": [{"name": p.name, "dir": p.dir} for p in chosen],
        "integration": [
            {
                "name": p.name,
                "dir": p.dir,
                "services": [x.name for x in p.services],
                "marker": f"{p.name}.integration",
            }
            for p in chosen
            if p.services
        ],
        "smoke": [
            {"name": p.name, "extra": c["extra"], "marker": c["marker"]}
            for p in chosen
            for c in p.checks()
            if c["kind"] == "smoke"
        ],
        "suites": [
            {"name": name, "args": shlex.join(args)}
            for name, args in workspace.suites.items()
        ],
        "pytest-args": shlex.join(workspace.pytest_args),
        "docs": (root / "mkdocs.yml").is_file(),
    }


def releasable(
    packages: dict[str, Package], ok_dir: Path, names: list[str]
) -> tuple[list[str], list[str]]:
    """Return the packages of `names` that may be released, then those that may not.

    A package may be released when every check of it left a marker file in
    `ok_dir` and its release requirements among `names` may be released too. Both lists
    are in release order.
    """
    selected: set[str] = {canonicalize_name(n) for n in names}
    passed: set[str] = set()
    blocked: list[str] = []
    for name in release_order(packages, selected):
        package = packages[name]
        checks_ok = all((ok_dir / c["marker"]).exists() for c in package.checks())
        if checks_ok and (package.release_requires & selected) <= passed:
            passed.add(name)
        else:
            blocked.append(name)
    return [n for n in release_order(packages, selected) if n in passed], blocked


def released(workspace: Workspace, tags: list[str]) -> list[Release]:
    """Return the release of each `<name>-v<version>` tag in `tags` that names a member."""
    found: list[Release] = []
    for tag in tags:
        name, _, version = tag.rpartition("-v")
        if name in workspace.packages:
            package = workspace.packages[name]
            found.append(Release(name, package.dir, package.module, version, tag))
    return found
