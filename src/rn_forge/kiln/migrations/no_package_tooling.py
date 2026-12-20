"""Remove the Python tooling an older kiln wrote into a no-package root.

A repository of an archetype with no Python product (`docs-site`, `node-lib`)
rendered before kiln stopped writing Python tooling carries `[tool.pyright]`,
`[tool.pytest]` and `[tool.ruff]` in its root `pyproject.toml`, the Python
tools in its `dev` group and `mkdocstrings` in its `docs` group. This removes
them and leaves every other table and entry.

Remove it once the repositories rendered before `kiln new` stopped writing
Python tooling into a no-package root have upgraded.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.documents import DocumentUtils

from rn_forge.kiln.migrations.base import Context, Migrated
from rn_forge.kiln.modules.core.tooling import distribution

__all__ = ["REMOVED_DEV", "REMOVED_DOCS", "REMOVED_TABLES", "migrate"]

REMOVED_TABLES = ("pyright", "pytest", "ruff")
"""The `[tool.*]` tables removed whole."""
REMOVED_DEV = frozenset(
    {
        "coverage",
        "import-linter",
        "pip-audit",
        "pip-licenses",
        "pyright",
        "pytest",
        "pytest-cov",
        "pytest-xdist",
        "ruff",
    }
)
"""The distributions removed from the `dev` group."""
REMOVED_DOCS = frozenset({"mkdocstrings"})
"""The distributions removed from the `docs` group."""


def migrate(context: Context) -> Migrated:
    """Remove the stale Python tooling from the root `pyproject.toml` of a no-package repository."""
    if context.config.manifest.python_product:
        return Migrated()
    path = context.root / "pyproject.toml"
    if not path.is_file():
        return Migrated()
    document = DocumentUtils.read_document(path)
    changed = _drop_tables(document)
    groups = document.get("dependency-groups", {})
    for group, names in (("dev", REMOVED_DEV), ("docs", REMOVED_DOCS)):
        changed = _drop_entries(groups, group, names) or changed
    if not changed:
        return Migrated()
    if not context.dry_run:
        DocumentUtils.write_document(path, document)
    return Migrated(written=frozenset({Path("pyproject.toml")}))


def _drop_tables(document: dict[str, object]) -> bool:
    tool = document.get("tool")
    if tool is None:
        return False
    present = [name for name in REMOVED_TABLES if name in tool]  # type: ignore[operator]
    for name in present:
        del tool[name]  # type: ignore[attr-defined]
    if present and not tool:
        del document["tool"]
    return bool(present)


def _drop_entries(
    groups: dict[str, list[str]], group: str, names: frozenset[str]
) -> bool:
    entries = groups.get(group)
    if entries is None:
        return False
    stale = [i for i, entry in enumerate(entries) if distribution(entry) in names]
    for index in reversed(stale):
        del entries[index]
    return bool(stale)
