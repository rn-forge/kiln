"""What each archetype is: its modules, its dependency set, and its gate.

Each shipped archetype is a directory here holding an `archetype.toml`. A
repo's `config.toml` selects one by name; `rn_forge.kiln.config` then adjusts
what the manifest states from the repo's settings.
"""

from __future__ import annotations

import functools
from importlib.resources import files
from typing import Literal

from pydantic import Field
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.models import StrictModel

from rn_forge.kiln.constants import KILN_GIT
from rn_forge.kiln.utils import versions

__all__ = [
    "KILN_REF",
    "RN_FORGE_MINIMUMS",
    "RN_FORGE_PREFIX",
    "RN_FORGE_SEEDS",
    "Archetype",
    "Dependencies",
    "load",
    "requirement",
    "shipped",
]

RN_FORGE_PREFIX = "rn-forge-"
"""Every distribution the dependency contract governs starts with this."""

RN_FORGE_SEEDS: dict[str, str] = {
    "rn-forge-commons": "0.10.8",
    "rn-forge-cli": "0.2.7",
    "rn-forge-tooling": "0.5.3",
    "rn-forge-web": "0.5.1",
    "rn-forge-auth": "0.2.5",
    "rn-forge-django": "0.7.5",
    "rn-forge-fastapi": "0.5.7",
    "rn-forge-sqlalchemy": "0.2.8",
    "rn-forge-data": "0.1.8",
}
"""The version `kiln new` and `kiln generate package` seed each rn-forge
requirement at. A repository owns the requirement afterwards, and nothing else
kiln renders reads this table
([ADR-0018](https://github.com/rn-forge/kiln/blob/main/docs/adr/ADR-0018.md))."""
RN_FORGE_MINIMUMS = {
    "rn-forge-commons": "0.8.1",
    "rn-forge-cli": "0.1.2",
    "rn-forge-tooling": "0.4.0",
    "rn-forge-web": "0.5.0",
    "rn-forge-auth": "0.1.0",
    "rn-forge-django": "0.6.0",
    "rn-forge-fastapi": "0.5.6",
    "rn-forge-sqlalchemy": "0.2.2",
    "rn-forge-data": "0.1.2",
}
"""The lowest floor `rn-forge-deps` accepts for each rn-forge requirement. Raise
one only when a template calls an API that the older release lacks."""
KILN_REF = "feature/v1"
"""The ref `kiln new` pins, until a kiln release is tagged."""


def kiln_command(ref: str, script: str = "kiln") -> str:
    """The command that runs kiln's *script* at *ref*, in its own environment."""
    return f'uvx --from "rn-forge-kiln @ {KILN_GIT}@{ref}" {script}'


_MANIFEST = "archetype.toml"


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


def requirement(distribution: str) -> str:
    """The version range pykit's *distribution* resolves to from PyPI.

    Raises:
        KeyError: *distribution* has no version in `RN_FORGE_SEEDS`.
    """
    version = RN_FORGE_SEEDS[distribution]
    return f"{distribution}>={version},<{versions.ceiling(version)}"
