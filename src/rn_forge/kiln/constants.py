"""Names every kiln module shares: archetypes, umbrella paths, remotes and verbs."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

__all__ = [
    "BACKUPS",
    "BACKUPS_KEPT",
    "CONFIG_PATH",
    "DOCS_SITE_VERBS",
    "DOCS_VERBS",
    "KILN_GIT",
    "KILN_REPO",
    "NGKIT_RAW",
    "NGKIT_REPO",
    "NODE_DEPENDENCY_FIELDS",
    "PYKIT_GIT",
    "PYKIT_RAW",
    "PYKIT_REPO",
    "RENDERED",
    "ROOT_VERBS",
    "STATE_PATH",
    "UMBRELLA",
    "WEB_APP_VERBS",
    "ArchetypeName",
]


class ArchetypeName(StrEnum):
    """The archetypes kiln ships; each value names one `archetypes/<name>/archetype.toml`."""

    DOCS_SITE = "docs-site"
    NODE_LIB = "node-lib"
    PYTHON_APP = "python-app"
    PYTHON_LIB = "python-lib"
    PYTHON_TOOL = "python-tool"
    PYTHON_WEB_API = "python-web-api"
    PYTHON_WEB_APP = "python-web-app"


UMBRELLA = Path(".rn-forge/kiln")
CONFIG_PATH = UMBRELLA / "config.toml"
STATE_PATH = UMBRELLA / "state.json"
BACKUPS = UMBRELLA / "backups"
BACKUPS_KEPT = 10
"""How many backup folders stay after an apply succeeds."""
RENDERED = UMBRELLA / "rendered"

KILN_REPO = "https://github.com/rn-forge/kiln"
PYKIT_REPO = "https://github.com/rn-forge/pykit"
NGKIT_REPO = "https://github.com/rn-forge/ngkit"
KILN_GIT = f"git+{KILN_REPO}"
PYKIT_GIT = f"git+{PYKIT_REPO}"
"""pykit's git source, without a ref."""
PYKIT_RAW = "https://raw.githubusercontent.com/rn-forge/pykit"
NGKIT_RAW = "https://raw.githubusercontent.com/rn-forge/ngkit"

ROOT_VERBS = (
    "setup",
    "sync",
    "validate",
    "lint",
    "format",
    "typecheck",
    "test",
    "test:coverage",
    "build",
    "version",
    "clean",
)
"""The root Taskfile's fixed vocabulary."""

WEB_APP_VERBS = ("dev",)
"""The root verbs a `python-web-app` adds: `dev` serves the API and the frontend
together. They wrap a dev server, so `tasks.extra_refs` cannot extend them."""

DOCS_SITE_VERBS = ("setup", "sync", "validate", "lint", "format", "build", "clean")
"""The root verbs a `docs-site` renders: the rest have no code to act on."""

DOCS_VERBS = ("docs:build", "docs:serve", "docs:generate")

NODE_DEPENDENCY_FIELDS = ("dependencies", "devDependencies")
