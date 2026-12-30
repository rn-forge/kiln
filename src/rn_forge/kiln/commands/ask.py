"""Questions `kiln new` asks on a terminal for a value nobody gave."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.runtime.console import Choice, console

from rn_forge.kiln import archetypes
from rn_forge.kiln.composition import catalog
from rn_forge.kiln.modules.core.names import module_name
from rn_forge.kiln.modules.node.frontends import FRONTENDS
from rn_forge.kiln.utils import printing

__all__ = ["Missing", "choose", "fill", "interactive", "text"]


@dataclass(frozen=True)
class Missing:
    """The values `new` asks for, each as given or as answered."""

    archetype: str
    owner: str | None
    backend: str | None
    frontend: str | None
    module: str | None


def interactive(*, yes: bool, json: bool) -> bool:
    """Whether `new` may ask: standard input is a terminal, without --yes or --json."""
    return sys.stdin.isatty() and not yes and not json


def choose(question: str, choices: Sequence[Choice], default: str | None) -> str:
    """Ask with a menu on a terminal, a numbered list off one."""
    # The numbered list, used off a terminal, reads markup; the arrow-key menu does not.
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        question = console.escape(question)
    return console.select(question, choices, default=default)


def text(question: str, default: str | None) -> str:
    """Ask until the answer is not empty; Enter takes *default* when there is one."""
    while True:
        answer = printing.prompt(question, default=default).strip()
        if answer:
            return answer


def fill(
    directory: Path,
    *,
    archetype: str,
    owner: str | None,
    backend: str | None,
    frontend: str | None,
    module: str | None,
    start: Mapping[str, Any],
    allow_untested: bool,
) -> Missing:
    """Ask for each value of `new` that no flag and no `--config` file gave.

    *start* is the converted document of the `--config` file, or empty. A value it
    gives stays `None`, so that the file's is kept. The caller has already taken
    *archetype* from it.
    """
    if not archetype:
        archetype = choose(
            "Archetype",
            [
                Choice(name, archetypes.load(name).description)
                for name in archetypes.shipped()
                if allow_untested
                or name not in archetypes.load(name).untested.get("archetype", [])
            ],
            None,
        )
    if owner is None and not DictUtils.get(start, "repository.owner"):
        owner = text("GitHub owner", None)
    specs = {spec.path: spec for spec in catalog.for_archetype(archetype)}
    untested = archetypes.load(archetype).untested
    unsupported = {name for name, row in FRONTENDS.items() if not row.scaffold}
    answers: dict[str, str | None] = {
        "backend": backend,
        "frontend": frontend,
    }
    paths = {
        "backend": "archetype.backend",
        "frontend": "archetype.frontend",
    }
    for flag, path in paths.items():
        spec = specs.get(path)
        if answers[flag] is not None or spec is None or spec.choices is None:
            continue
        if DictUtils.get(start, path) is not None:
            continue
        hidden = [] if allow_untested else untested.get(flag, [])
        default = spec.default
        answers[flag] = choose(
            flag.capitalize(),
            [
                Choice(choice)
                for choice in spec.choices
                if choice not in hidden and choice not in unsupported
            ],
            default if isinstance(default, str) else None,
        )
    if (
        module is None
        and "archetype.module" in specs
        and DictUtils.get(start, "archetype.module") is None
    ):
        name = DictUtils.get(start, "repository.name")
        suggested = name if isinstance(name, str) else directory.name
        module = text("Import module", module_name(suggested))
    return Missing(
        archetype,
        owner,
        answers["backend"],
        answers["frontend"],
        module,
    )
