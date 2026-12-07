"""Questions `kiln new` asks on a terminal for a value no flag gave."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from rn_forge.commons.runtime.console import console

from rn_forge.kiln import archetypes
from rn_forge.kiln.modules.core.config import catalog
from rn_forge.kiln.modules.core.names import module_name

__all__ = ["Missing", "choose", "fill", "interactive", "text"]


@dataclass(frozen=True)
class Missing:
    """The values `new` asks for, each as given or as answered."""

    archetype: str
    owner: str | None
    docs: str | None
    backend: str | None
    frontend: str | None
    module: str | None


def interactive(*, yes: bool, json: bool) -> bool:
    """Whether `new` may ask: standard input is a terminal, without --yes or --json."""
    return sys.stdin.isatty() and not yes and not json


def choose(question: str, choices: Sequence[str], default: str | None) -> str:
    """Ask until the answer is one of *choices*, by value or 1-based number."""
    for number, choice in enumerate(choices, start=1):
        marker = " (default)" if choice == default else ""
        console.print(f"  {number}) {choice}{marker}")
    while True:
        answer = console.prompt(question, default=default).strip()
        if answer in choices:
            return answer
        if answer.isdecimal() and 1 <= int(answer) <= len(choices):
            return choices[int(answer) - 1]
        console.info("{} is not one of the choices", answer or "an empty answer")


def text(question: str, default: str | None) -> str:
    """Ask until the answer is not empty; Enter takes *default* when there is one."""
    while True:
        answer = console.prompt(question, default=default).strip()
        if answer:
            return answer


def fill(
    directory: Path,
    *,
    archetype: str,
    owner: str | None,
    docs: str | None,
    backend: str | None,
    frontend: str | None,
    module: str | None,
    config: str | None,
    allow_untested: bool,
) -> Missing:
    """Ask for each value of `new` that no flag and no `--config` gave."""
    if not archetype:
        archetype = choose("Archetype", archetypes.shipped(), None)
    if owner is None and config is None:
        owner = text("GitHub owner", None)
    specs = {spec.path: spec for spec in catalog.for_archetype(archetype)}
    untested = archetypes.load(archetype).untested
    answers: dict[str, str | None] = {
        "docs": docs,
        "backend": backend,
        "frontend": frontend,
    }
    paths = {
        "docs": "docs.profile",
        "backend": f"archetype.{archetype}.backend",
        "frontend": f"archetype.{archetype}.frontend",
    }
    for flag, path in paths.items():
        spec = specs.get(path)
        if answers[flag] is not None or spec is None or spec.choices is None:
            continue
        hidden = [] if allow_untested else untested.get(flag, [])
        default = "mkdocs" if flag == "docs" else spec.default
        answers[flag] = choose(
            "Docs profile" if flag == "docs" else flag.capitalize(),
            [choice for choice in spec.choices if choice not in hidden],
            default if isinstance(default, str) else None,
        )
    if module is None and f"archetype.{archetype}.module" in specs:
        module = text("Import module", module_name(directory.name))
    return Missing(
        archetype,
        owner,
        answers["docs"],
        answers["backend"],
        answers["frontend"],
        module,
    )
