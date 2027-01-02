"""The Nx adapter: the only module that runs `pnpm exec nx`."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from rn_forge.kiln.devops import package_json, proc


@dataclass(frozen=True)
class Project:
    """An Nx project: its root, relative to the workspace root, and its targets."""

    root: str
    targets: frozenset[str]


@dataclass(frozen=True)
class Package:
    """A project's package: its `package.json` name and version, and its root."""

    name: str
    root: str
    version: str


def workspace(root: Path) -> dict[str, Project]:
    """Return every Nx project by name, from one `pnpm exec nx graph --file=stdout`."""
    result = proc.run(
        ["pnpm", "exec", "nx", "graph", "--file=stdout"],
        cwd=root,
        capture=True,
        check=True,
    )
    nodes = json.loads(result.stdout)["graph"]["nodes"]
    return {
        name: Project(node["data"]["root"], frozenset(node["data"].get("targets", {})))
        for name, node in nodes.items()
    }


def packages(root: Path) -> dict[str, Package]:
    """Return every project whose package.json has a string name and version, by package name."""
    found: dict[str, Package] = {}
    for project in workspace(root).values():
        try:
            data = package_json.read(root / project.root)
        except OSError, ValueError:
            continue
        name, version = data.get("name"), data.get("version")
        if isinstance(name, str) and isinstance(version, str):
            found[name] = Package(name, project.root, version)
    return found
