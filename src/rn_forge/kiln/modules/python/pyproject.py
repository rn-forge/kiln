"""Reconciling a repository's `pyproject.toml` files toward what the checks expect.

The expected values here are the ones `check 8a` reads, so a reconciled file
passes it.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from copy import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import (
    KilnConfig,
    api_package,
    api_settings,
    backend_row,
    for_config,
    internal_packages,
    is_virtual_root,
    member_module,
    package_module,
    program_name,
    pyproject_paths,
)
from rn_forge.kiln.modules.core.names import module_name
from rn_forge.kiln.modules.core.tooling import distribution
from rn_forge.kiln.modules.core.versions import PYTHON_VERSION

__all__ = [
    "PYRIGHT_EXPECTED",
    "PYTEST_ADDOPTS",
    "PYTHON_TOOLS",
    "REQUIRES_PYTHON",
    "RUFF_TARGET",
    "drop_root_project",
    "join_internal",
    "join_workspace",
    "pin_ruff_target",
    "reconcile_pyproject",
    "reconcile_pyprojects",
    "test_glob",
    "tidy",
]

REQUIRES_PYTHON = f">={PYTHON_VERSION}"
RUFF_TARGET = "py" + PYTHON_VERSION.replace(".", "")
PYTEST_ADDOPTS = (
    "-ra --import-mode=importlib -n auto --durations=10 --durations-min=1.0"
)
PYTEST_MARKERS = ["slow: left out by task validate:quick"]
PYRIGHT_EXPECTED = {"typeCheckingMode": "strict", "reportMissingTypeStubs": False}
RUFF_TEST_IGNORES = {"S101", "D", "ANN", "PLR2004", "TID251"}

PYTHON_TOOLS = [
    "import-linter>=2.15",
    "pip-audit>=2.10",
    "pip-licenses>=5",
    "pyright>=1.1",
    "pytest>=9.1",
    "pytest-cov>=7.1",
    "pytest-xdist>=3.8",
    "ruff>=0.16",
]
"""The `dev` tools the Python archetypes' tasks run."""


@dataclass(frozen=True)
class _Target:
    """One `pyproject.toml` and what the reconcile writes into it."""

    path: Path
    name: str
    module: str
    role: Literal["root", "workspace-root", "member"]
    venv_path: str
    dependencies: tuple[str, ...]
    lib: bool
    groups: Mapping[str, Sequence[str]]
    extra_dev: tuple[str, ...]

    @property
    def is_root(self) -> bool:
        return self.role != "member"

    @property
    def is_workspace_root(self) -> bool:
        return self.role == "workspace-root"


def reconcile_pyprojects(
    root: Path, config: KilnConfig, groups: Mapping[str, Sequence[str]]
) -> None:
    """Reconcile every `pyproject.toml` the archetype expects under *root*.

    *groups* are the root's dependency groups, by group name.
    """
    for relative in pyproject_paths(config):
        reconcile_pyproject(root, config, relative, groups)


def reconcile_pyproject(
    root: Path,
    config: KilnConfig,
    relative: Path,
    groups: Mapping[str, Sequence[str]],
) -> None:
    """Reconcile the `pyproject.toml` at *relative* under *root*.

    *groups* are the root's dependency groups, by group name.
    """
    workspace = config.manifest.layout == "workspace"
    web = config.manifest.layout == "web"
    scripted = config.manifest.layout == "single"
    path = root / relative
    is_root = path.parent == root
    is_member = not is_root
    is_workspace_root = is_virtual_root(config) and is_root
    directory = path.parent.relative_to(root).as_posix()
    name = _member_name(config, path, root, directory, web=web, is_member=is_member)
    internal = is_member and _is_internal(config, directory)
    if (workspace or internal) and is_member:
        module = member_module(config, directory)
    elif scripted and is_root:
        module = package_module(config)
    else:
        module = module_name(name)
    role = "member" if is_member else "workspace-root" if is_workspace_root else "root"
    _reconcile(
        _Target(
            path=path,
            name=name,
            module=module,
            role=role,
            venv_path=os.path.relpath(root, path.parent) or ".",
            dependencies=()
            if is_workspace_root or internal
            else _dependencies(config, name),
            lib=workspace,
            groups=groups,
            extra_dev=_extra_dev(config, directory, web=web, is_member=is_member),
        )
    )
    if web and is_member:
        document = DocumentUtils.read_document(path)
        document["project"].pop("scripts", None)
        DocumentUtils.write_document(path, document)
        tidy(path)
    if scripted and is_root:
        _write_script(path, config)


def _write_script(path: Path, config: KilnConfig) -> None:
    """Make the program's console script the only one in *path*."""
    document = DocumentUtils.read_document(path)
    # Replaced whole: `uv init` wrote a script under the repository's name.
    document["project"].pop("scripts", None)
    DocumentUtils.write_document(path, document)
    target = f"{package_module(config)}.main:app"
    DocumentUtils.update(path, {"project": {"scripts": {program_name(config): target}}})
    tidy(path)


def _is_internal(config: KilnConfig, directory: str) -> bool:
    return any(p["dir"] == directory for p in internal_packages(config))


def drop_root_project(root: Path, config: KilnConfig, *, write: bool = True) -> bool:
    """Remove a virtual root's `[project]` table; whether it was there.

    With `write=False` it answers the same and writes nothing.
    """
    if not is_virtual_root(config):
        return False
    removed = _remove_project(root / "pyproject.toml", write=write)
    if removed and write:
        tidy(root / "pyproject.toml")
    return removed


def pin_ruff_target(root: Path, config: KilnConfig, *, write: bool = True) -> bool:
    """Pin a Python archetype's virtual root `[tool.ruff] target-version`; whether it changed.

    ruff takes its target only from `requires-python` in the file that holds its
    configuration, and a virtual root has none. A value newer than
    `RUFF_TARGET` stays. With `write=False` it answers the same and writes
    nothing.
    """
    path = root / "pyproject.toml"
    if (
        not config.manifest.python_product
        or not is_virtual_root(config)
        or not path.exists()
    ):
        return False
    document = DocumentUtils.read_document(path)
    tool = document.setdefault("tool", {})
    ruff = tool.setdefault("ruff", {})
    current = ruff.get("target-version")
    wanted = _ruff_target(current)
    if current == wanted:
        return False
    if not write:
        return True
    ruff["target-version"] = wanted
    DocumentUtils.write_document(path, document)
    blank_before_tables(path)
    return True


def _ruff_target(current: object) -> str:
    """*current* when it is a target newer than `RUFF_TARGET`, else `RUFF_TARGET`."""
    if isinstance(current, str) and _version(current) > _version(RUFF_TARGET):
        return current
    return RUFF_TARGET


def _version(target: str) -> tuple[int, int]:
    """The (major, minor) a `py<major><minor>` *target* names, or (0, 0)."""
    match = re.fullmatch(r"py(\d)(\d+)", target)
    return (int(match[1]), int(match[2])) if match else (0, 0)


def _current_ruff_target(path: Path) -> object:
    """The `[tool.ruff] target-version` *path* has now, or `None`."""
    document = DictUtils.as_mapping(DocumentUtils.read(path, missing_ok=True))
    tool = DictUtils.as_mapping(document.get("tool"))
    return DictUtils.as_mapping(tool.get("ruff")).get("target-version")


def _remove_project(path: Path, *, write: bool = True) -> bool:
    if not path.exists():
        return False
    document = DocumentUtils.read_document(path)
    if "project" not in document:
        return False
    if write:
        del document["project"]
        DocumentUtils.write_document(path, document)
    return True


def _dependencies(config: KilnConfig, name: str) -> tuple[str, ...]:
    required = for_config(config).dependencies.required
    return tuple(
        archetypes.requirement(d)
        for d in required
        if distribution(d) != distribution(name)
    )


def _member_name(
    config: KilnConfig,
    path: Path,
    root: Path,
    directory: str,
    *,
    web: bool,
    is_member: bool,
) -> str:
    api_name = api_package(config)
    if (
        web
        and is_member
        and api_name is not None
        and not _is_internal(config, directory)
    ):
        return api_name
    return path.parent.name if path.parent != root else config.name


def _extra_dev(
    config: KilnConfig, directory: str, *, web: bool, is_member: bool
) -> tuple[str, ...]:
    row = backend_row(config)
    if (
        web
        and is_member
        and row is not None
        and row.starter
        and not _is_internal(config, directory)
    ):
        return ("uvicorn>=0.30", "httpx>=0.28.1")
    return ()


def _reconcile(target: _Target) -> None:
    path = target.path
    updates: dict[str, object] = {
        "tool": _tool_table(target, _current_ruff_target(path))
    }
    if target.is_workspace_root:
        _remove_project(path)
    else:
        updates["project"] = _project_table(target)
    if target.is_root:
        updates["dependency-groups"] = {
            group: [
                *_existing_list(path, "dependency-groups", group),
                *target.groups[group],
            ]
            for group in ("dev", "docs")
        }
    elif target.extra_dev:
        updates["dependency-groups"] = {
            "dev": [
                *_existing_list(path, "dependency-groups", "dev"),
                *target.extra_dev,
            ],
        }
    DocumentUtils.update(path, updates)
    if "dependency-groups" in updates:
        document = DocumentUtils.read_document(path)
        for group in document["dependency-groups"].values():
            _sort_group(group)
        DocumentUtils.write_document(path, document)
    _multiline_lists(path)
    tidy(path)


def _project_table(target: _Target) -> dict[str, object]:
    project: dict[str, object] = {"requires-python": REQUIRES_PYTHON}
    lib_member = target.lib and not target.is_root
    if (target.is_root and not target.is_workspace_root) or lib_member:
        project["readme"] = "README.md"
    if target.dependencies:
        existing = _existing_list(target.path, "project", "dependencies")
        project["dependencies"] = [*existing, *target.dependencies]
    return project


def test_glob(*, workspace_root: bool) -> str:
    """The `per-file-ignores` glob that names a repository's tests."""
    return "**/tests/*" if workspace_root else "tests/*"


def _tool_table(target: _Target, ruff_target: object) -> dict[str, object]:
    tests = test_glob(workspace_root=target.is_workspace_root)
    tool: dict[str, object] = {
        "pyright": {**PYRIGHT_EXPECTED, "venv": ".venv", "venvPath": target.venv_path},
        "pytest": {
            "ini_options": {"addopts": PYTEST_ADDOPTS, "markers": PYTEST_MARKERS}
        },
    }
    if not (target.lib and not target.is_root):
        ruff: dict[str, object] = {
            "lint": {"per-file-ignores": {tests: sorted(RUFF_TEST_IGNORES)}}
        }
        if target.is_workspace_root:
            ruff["target-version"] = _ruff_target(ruff_target)
        tool["ruff"] = ruff
    if not target.is_workspace_root:
        tool["uv"] = {
            "build-backend": {
                "module-name": target.module,
                "source-exclude": ["**/.DS_Store"],
            }
        }
    if target.is_root and not target.lib:
        # pykit's workspace sources resolve per tag.
        uv = cast("dict[str, object]", tool.setdefault("uv", {}))
        uv["no-sources"] = True
    if target.lib and target.is_workspace_root:
        tool["pyright"] = {
            **cast("dict[str, object]", tool["pyright"]),
            "include": ["packages"],
        }
        tool["pytest"] = {
            "ini_options": {
                "addopts": PYTEST_ADDOPTS,
                "markers": PYTEST_MARKERS,
                "testpaths": ["packages"],
            }
        }
    return tool


def join_workspace(pyproject: Path, relative: str, name: str) -> None:
    """List *relative* in the root's workspace members, sources and `workspace` group."""
    members = [*_existing_list(pyproject, "tool", "uv", "workspace", "members")]
    group = _existing_list(pyproject, "dependency-groups", "workspace")
    dev: list[Any] = _existing_list(pyproject, "dependency-groups", "dev")
    include = {"include-group": "workspace"}
    DocumentUtils.update(
        pyproject,
        {
            "tool": {
                "uv": {
                    "workspace": {
                        "members": members
                        if relative in members
                        else [*members, relative]
                    },
                    "sources": {name: {"workspace": True}},
                }
            },
            "dependency-groups": {
                "workspace": [*group, name],
                "dev": dev if include in dev else [include, *dev],
            },
        },
    )
    _multiline_lists(pyproject)
    tidy(pyproject)


def _sort_group(array: Any) -> None:
    """Sort a round-trip TOML dependency *array* by normalized distribution name.

    Inline tables (`{ include-group = ... }`) follow the strings. A trailing
    comment stays on its entry, and a comment on lines of its own travels with
    the entry below it.
    """
    groups: list[Any] = array._value  # tomlkit has no public reorder
    commas = [g.comma for g in groups if g.comma is not None]
    carried: list[Any] = []
    strings: list[list[Any]] = []
    tables: list[list[Any]] = []
    for group in groups:
        carried.append(group)
        if isinstance(group.value, str):
            strings.append(carried)
        elif isinstance(group.value, Mapping):
            tables.append(carried)
        else:
            continue
        carried = []
    strings.sort(key=lambda chunk: distribution(str(chunk[-1].value)))
    ordered = [group for chunk in (*strings, *tables, carried) for group in chunk]
    for group in ordered[:-1]:
        if group.comma is None and group.value is not None and commas:
            group.comma = copy(commas[0])
    groups[:] = ordered
    entries: list[object] = [chunk[-1].value for chunk in (*strings, *tables)]
    list[object].__setitem__(array, slice(None), entries)  # not tomlkit's override
    array._reindex()


_TABLE_HEADER = re.compile(r"^\[\[?[A-Za-z0-9_.\"'-]+\]\]?$")


def tidy(path: Path) -> None:
    """Sort `[tool.pyright]`'s keys, when there is one, and put a blank line before every table."""
    document = DocumentUtils.read_document(path)
    pyright = document.get("tool", {}).get("pyright")
    if pyright is not None:
        for key in sorted(pyright):
            pyright[key] = pyright.pop(key)
        DocumentUtils.write_document(path, document)
    blank_before_tables(path)


def blank_before_tables(path: Path) -> None:
    """Put a blank line before every table header of *path*."""
    lines: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if lines and lines[-1] and _TABLE_HEADER.match(line):
            lines.append("")
        lines.append(line)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _multiline_lists(path: Path) -> None:
    """Rewrite *path*'s non-empty dependency and author lists one entry per line.

    Inline-table entries are respaced as `{ key = value }`, as taplo and uv write them.
    """
    document = DocumentUtils.read_document(path)
    DocumentUtils.multiline_arrays(
        document,
        "project.dependencies",
        "project.authors",
        *(
            f"dependency-groups.{name}"
            for name in DictUtils.as_mapping(document.get("dependency-groups"))
        ),
    )
    DocumentUtils.write_document(path, document)


def _existing_list(path: Path, *keys: str) -> list[str]:
    """The list already at *keys* in *path*'s document, or `[]`.

    `DocumentUtils.update` deep-merges tables but replaces lists wholesale, so
    callers that mean to extend a list read it first.
    """
    return DictUtils.get_strings(
        DocumentUtils.read(path, missing_ok=True), ".".join(keys)
    )


def join_internal(root: Path, config: KilnConfig, relative: str, name: str) -> None:
    """List the internal package *relative* as a workspace member the API depends on."""
    pyproject = root / "pyproject.toml"
    members = _existing_list(pyproject, "tool", "uv", "workspace", "members")
    if relative not in members:
        members = [*members, relative]
    DocumentUtils.update(
        pyproject, {"tool": {"uv": {"workspace": {"members": members}}}}
    )
    api = api_settings(config)
    shipped = root / api.api_dir / "pyproject.toml" if api is not None else pyproject
    dependencies = _existing_list(shipped, "project", "dependencies")
    if name not in dependencies:
        dependencies = [*dependencies, name]
    DocumentUtils.update(
        shipped,
        {
            "project": {"dependencies": dependencies},
            "tool": {"uv": {"sources": {name: {"workspace": True}}}},
        },
    )
    for path in dict.fromkeys((pyproject, shipped)):
        _multiline_lists(path)
        tidy(path)
