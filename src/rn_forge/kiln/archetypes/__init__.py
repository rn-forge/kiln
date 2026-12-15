"""What each archetype is: its modules, its dependency set, and its gate.

Each shipped archetype is a directory here holding an `archetype.toml`. A
repo's `config.toml` selects one by name; the `lifecycle` flag and the docs
profile then adjust what the manifest states.
"""

from __future__ import annotations

import functools
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from pydantic import Field
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.models import StrictModel

from rn_forge.kiln.constants import KILN_GIT
from rn_forge.kiln.utils import versions

if TYPE_CHECKING:
    from rn_forge.kiln.config import KilnConfig

__all__ = [
    "KILN_REF",
    "RN_FORGE_PREFIX",
    "RN_FORGE_TAGS",
    "Archetype",
    "Dependencies",
    "for_config",
    "is_virtual_root",
    "load",
    "pyproject_paths",
    "requirement",
    "shipped",
]

RN_FORGE_PREFIX = "rn-forge-"
"""Every distribution the dependency contract governs starts with this."""

RN_FORGE_TAGS = {
    "rn-forge-commons": "rn-forge-commons-v0.10.8",
    "rn-forge-cli": "rn-forge-cli-v0.2.6",
    "rn-forge-tooling": "rn-forge-tooling-v0.5.2",
    "rn-forge-web": "rn-forge-web-v0.5.1",
    "rn-forge-auth": "rn-forge-auth-v0.2.5",
    "rn-forge-django": "rn-forge-django-v0.7.5",
    "rn-forge-fastapi": "rn-forge-fastapi-v0.5.7",
    "rn-forge-sqlalchemy": "rn-forge-sqlalchemy-v0.2.8",
    "rn-forge-data": "rn-forge-data-v0.1.8",
}
"""pykit's release tags, read from pykit on 2026-12-09
(`release-17`). A requirement's floor is its tag's version
([ADR-0018](https://github.com/rn-forge/kiln/blob/main/docs/adr/ADR-0018.md))."""
KILN_REF = "feature/v1"
"""The ref `kiln new` pins, until a kiln release is tagged."""


def kiln_command(ref: str, script: str = "kiln") -> str:
    """The command that runs kiln's *script* at *ref*, in its own environment."""
    return f'uvx --from "rn-forge-kiln @ {KILN_GIT}@{ref}" {script}'


_MANIFEST = "archetype.toml"
_TOOLING = "rn-forge-tooling"

_MKDOCS_VALIDATE = ("docs:build",)


class Dependencies(StrictModel):
    """The rn-forge dependency set an archetype holds a repo to."""

    required: list[str] = Field(default_factory=list)
    """Distributions some distributable in the repo must depend on."""
    allowed: list[str] = Field(default_factory=list)
    """Every rn-forge distribution the repo may name, for any purpose."""


class Archetype(StrictModel):
    """One archetype's manifest."""

    name: str
    description: str
    """One line `kiln new` shows beside the archetype's name."""
    modules: list[str]
    """The modules this archetype enables, in apply order."""
    settings: str = "ArchetypeSettings"
    """The model, by class name, that validates this archetype's `[archetype]` table."""
    layout: Literal["single", "workspace", "web", "node", "docs"]
    """How the repository is laid out: one package, a library workspace, an API workspace, a node workspace, or a docs site."""
    stack: list[Literal["python", "node"]]
    """The toolchains the product code uses."""
    python_product: bool
    """Whether the repository ships Python code of its own."""
    frontend: bool
    """Whether the repository has a frontend member."""
    lifecycle: bool = False
    """Whether the repository installs itself as a tool (`kiln self` verbs)."""
    releases: list[Literal["tag-exists", "pypi", "nx-dispatch", "npm", "none"]]
    """The `ci.release` modes this archetype takes; the first is its default."""
    fixed: dict[str, bool | str] = Field(default_factory=dict)
    """Config keys, by dotted path, whose value this archetype fixes."""
    dependencies: Dependencies
    forbidden_tools: list[str]
    """Tools a CI step may never invoke directly."""
    entrypoint_exempt: list[str] = Field(default_factory=list)
    """Workflow `run:` texts, stripped, that `ci-entrypoint` lets through."""
    required_validate: list[str]
    """Tasks that must stay reachable from `validate` — a render test holds it."""
    untested: dict[str, list[str]] = Field(default_factory=dict)
    """`kiln new` flag name to the values of it this kiln has not exercised yet."""


def shipped() -> tuple[str, ...]:
    """The name of every archetype this kiln ships, sorted."""
    root = files(__name__)
    return tuple(
        sorted(
            entry.name.replace("_", "-")
            for entry in root.iterdir()
            if entry.is_dir() and entry.joinpath(_MANIFEST).is_file()
        )
    )


@functools.cache
def load(name: str) -> Archetype:
    """The manifest of the archetype called *name*.

    Raises:
        AppException: This kiln ships no such archetype, or its manifest is invalid.
    """
    manifest = files(__name__).joinpath(name.replace("-", "_"), _MANIFEST)
    if name not in shipped():
        raise AppException(
            "Unknown archetype {!r} — this kiln ships {}", name, ", ".join(shipped())
        )
    document = DocumentUtils.read(manifest)
    return Archetype.parse(document, source=f"archetype {name!r}")


def for_config(config: KilnConfig) -> Archetype:
    """The archetype *config* names, adjusted by its flags.

    `lifecycle = true` adds `rn-forge-tooling` to the dependency set,
    the API's `backend` (a web archetype only) adds `rn-forge-<backend>`, and
    `docs.profile = "mkdocs"` adds the docs gate and an enabled licences check
    adds its task to `required_validate`.

    Raises:
        AppException: The config names an archetype this kiln does not ship.
    """
    archetype = load(config.archetype)
    required = list(archetype.dependencies.required)
    allowed = list(archetype.dependencies.allowed)
    # config.py imports this package, so a module-level import cycles.
    from rn_forge.kiln.config import api_settings

    api = api_settings(config)
    if api is not None and api.backend:
        framework = f"{RN_FORGE_PREFIX}{api.backend}"
        required += [framework] if framework not in required else []
        allowed += [framework] if framework not in allowed else []
    if config.lifecycle:
        required += [_TOOLING] if _TOOLING not in required else []
        allowed += [_TOOLING] if _TOOLING not in allowed else []

    required_validate = list(archetype.required_validate)
    if config.docs_profile == "mkdocs":
        required_validate += _MKDOCS_VALIDATE
    if config.licenses_enabled:
        stack = "node" if archetype.layout == "node" else "python"
        required_validate.append(f"{stack}:lint:licenses")

    return archetype.model_copy(
        update={
            "dependencies": Dependencies(required=required, allowed=allowed),
            "required_validate": required_validate,
        }
    )


def requirement(distribution: str) -> str:
    """The version range pykit's *distribution* resolves to from PyPI.

    Raises:
        KeyError: *distribution* has no release tag in `RN_FORGE_TAGS`.
    """
    version = RN_FORGE_TAGS[distribution].rpartition("-v")[2]
    return f"{distribution}>={version},<{versions.ceiling(version)}"


def pyproject_paths(config: KilnConfig) -> tuple[Path, ...]:
    """Every `pyproject.toml` in the repo: the root, plus each workspace member."""
    from rn_forge.kiln.config import members

    return (
        Path("pyproject.toml"),
        *(Path(p) / "pyproject.toml" for p in members(config)),
    )


def is_virtual_root(config: KilnConfig) -> bool:
    """Whether the root `pyproject.toml` is a virtual workspace root with no `[project]`."""
    return config.manifest.layout != "single"
