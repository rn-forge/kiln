"""The Nx projects tagged `publishable`, read from `project.json` and `package.json`."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from rn_forge.kiln.devops import package_json

_SKIP = frozenset({"node_modules", "dist", ".git", ".nx"})


class CycleError(ValueError):
    """The publishable projects depend on each other in a cycle."""


@dataclass(frozen=True)
class Project:
    """A publishable project: its name, version, directory, package and dependencies."""

    name: str
    version: str
    dir: str
    package: str
    dependencies: frozenset[str]


def _walk(root: Path, rel: str) -> list[str]:
    found: list[str] = []
    for entry in sorted(os.scandir(root / rel), key=lambda e: e.name):
        if entry.is_dir():
            if entry.name not in _SKIP:
                found += _walk(
                    root, os.path.join(rel, entry.name) if rel else entry.name
                )
        elif entry.name == "project.json":
            found.append(rel)
    return found


def find(root: Path) -> list[Project]:
    """Return the publishable projects under `root`, sorted by project name.

    Raises:
        OSError: A file cannot be read.
        ValueError: A `project.json` or `package.json` is malformed.
    """
    projects: list[Project] = []
    for rel in _walk(root, ""):
        path = root / rel / "project.json"
        try:
            project = json.loads(path.read_text(encoding="utf-8"))
            if "publishable" not in (project.get("tags") or []):
                continue
            manifest = package_json.read(root / rel)
        except (OSError, ValueError) as error:
            raise ValueError(f"{path}: {error}") from error
        dependencies: set[str] = set()
        for field in package_json.DEPENDENCY_FIELDS:
            dependencies.update(cast("dict[str, Any]", manifest.get(field) or {}))
        projects.append(
            Project(
                str(project.get("name")),
                str(manifest.get("version")),
                rel or ".",
                str(manifest.get("name")),
                frozenset(dependencies),
            )
        )
    return sorted(projects, key=lambda p: p.name)


def ordered(projects: list[Project]) -> list[Project]:
    """Return `projects` with each one after the publishable projects it depends on.

    Raises:
        CycleError: No remaining project has all its dependencies done.
    """
    packages = {p.package: p for p in projects}
    done: list[Project] = []
    while len(done) < len(projects):
        ready = next(
            (
                p
                for p in projects
                if p not in done
                and all(
                    d not in packages or packages[d] is p or packages[d] in done
                    for d in p.dependencies
                )
            ),
            None,
        )
        if ready is None:
            raise CycleError("dependency cycle among publishable projects")
        done.append(ready)
    return done
