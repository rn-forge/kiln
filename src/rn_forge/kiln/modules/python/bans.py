"""Ruff's `TID251` ban table, rendered into each `pyproject.toml` from the replacement map."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln.config import (
    KilnConfig,
    members,
    pyproject_paths,
    raw_imports,
)
from rn_forge.kiln.modules.core.tooling import distribution
from rn_forge.kiln.modules.python import replacements
from rn_forge.kiln.modules.python.checks.rn_forge_deps import declared_floors
from rn_forge.kiln.modules.python.pyproject import blank_before_tables, test_glob
from rn_forge.kiln.utils import versions

__all__ = ["reconcile"]

CODE = "TID251"
SCRIPTS = "scripts/**"


def reconcile(root: Path, config: KilnConfig, *, write: bool = True) -> list[Path]:
    """Bring each pyproject.toml's kiln-owned TID251 keys up to date.

    Returns the relative paths whose keys differed (rewritten when *write*).
    """
    entries = replacements.load_map()
    paths = [
        relative
        for relative in pyproject_paths(config)
        if (root / relative).exists()
        and not (
            config.manifest.layout == "workspace" and relative != Path("pyproject.toml")
        )
    ]
    changed: list[Path] = []
    for relative in paths:
        path = root / relative
        workspace_root = _is_workspace_root(config, relative)
        floors = _floors(root, config, relative, workspace_root)
        document = DocumentUtils.read_document(path)
        if _is_tooling_root(document, floors):
            continue
        if not _sync(
            document,
            _messages(replacements.applicable(entries, floors)),
            test_glob(workspace_root=workspace_root),
            _exempt_globs(root, config, relative, workspace_root),
        ):
            continue
        changed.append(relative)
        if write:
            DocumentUtils.write_document(path, document)
            blank_before_tables(path)
    return changed


def _is_tooling_root(document: Any, floors: dict[str, str]) -> bool:
    """Whether a `pyproject.toml` has no ruff table and declares no rn-forge floor."""
    return "ruff" not in document.get("tool", {}) and not floors


def _is_workspace_root(config: KilnConfig, relative: Path) -> bool:
    return relative == Path("pyproject.toml") and config.manifest.layout != "single"


def _floors(
    root: Path, config: KilnConfig, relative: Path, workspace_root: bool
) -> dict[str, str]:
    """The declared floors of *relative*, merged with every member's at a workspace root."""
    sources = pyproject_paths(config) if workspace_root else (relative,)
    floors: dict[str, str] = {}
    for source in sources:
        if not (root / source).exists():
            continue
        for name, floor in declared_floors(DocumentUtils.read(root / source)).items():
            current = floors.get(name)
            if current is None or versions.key(floor) > versions.key(current):
                floors[name] = floor
    return floors


def _messages(entries: tuple[replacements.Replacement, ...]) -> dict[str, str]:
    return {
        entry.name: f"use {entry.use} ({entry.package} >= {entry.since})"
        for entry in entries
    }


def _exempt_globs(
    root: Path, config: KilnConfig, relative: Path, workspace_root: bool
) -> set[str]:
    """The `per-file-ignores` keys, beyond the test glob, that exempt files from TID251."""
    found: set[str] = set()
    if relative == Path("pyproject.toml"):
        found.update(raw_imports(config))
        found.add(SCRIPTS)
    if not workspace_root:
        return found
    providers = {name for name, _ in replacements.PACKAGES}
    for member in members(config):
        path = root / member / "pyproject.toml"
        if not path.exists():
            continue
        name = DictUtils.get_mapping(DocumentUtils.read(path), "project").get("name")
        if isinstance(name, str) and distribution(name) in providers:
            found.add(f"{member}/src/**")
    return found


def _sync(document: Any, bans: dict[str, str], tests: str, exempt: set[str]) -> bool:
    """Edit *document* toward the owned keys; whether anything changed."""
    ruff = document.setdefault("tool", {}).setdefault("ruff", {})
    lint = ruff.setdefault("lint", {})
    changed = _sync_select(lint, bool(bans))
    changed |= _sync_table(lint, bans)
    ignores = lint.setdefault("per-file-ignores", {})
    for glob in (tests, *sorted(exempt)):
        current = [str(code) for code in ignores.get(glob, [])]
        if CODE not in current and "ALL" not in current:
            ignores[glob] = sorted({*current, CODE})
            changed = True
    for glob in [g for g, codes in ignores.items() if list(codes) == [CODE]]:
        if glob != tests and glob not in exempt:
            del ignores[glob]
            changed = True
    return changed


def _sync_select(lint: Any, banned: bool) -> bool:
    current = [str(code) for code in lint.get("extend-select", [])]
    wanted = sorted({*current, CODE}) if banned else [c for c in current if c != CODE]
    if wanted == current:
        return False
    if wanted:
        lint["extend-select"] = wanted
    else:
        del lint["extend-select"]
    return True


def _sync_table(lint: Any, bans: dict[str, str]) -> bool:
    tidy_imports = lint.get("flake8-tidy-imports")
    current = dict(tidy_imports.get("banned-api", {})) if tidy_imports else {}
    wanted = {name: {"msg": message} for name, message in bans.items()}
    if {k: dict(v) for k, v in current.items()} == wanted:
        return False
    if wanted:
        lint.setdefault("flake8-tidy-imports", {})["banned-api"] = wanted
        return True
    del tidy_imports["banned-api"]
    if not tidy_imports:
        del lint["flake8-tidy-imports"]
    return True
