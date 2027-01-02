"""`kiln configure`: ask each config key, preview the change, then apply it."""

from __future__ import annotations

import copy
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

from rn_forge.cli import Argument
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.generation import Action
from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.runtime.console import Choice

from rn_forge.kiln.commands import ask, output
from rn_forge.kiln.commands.finalize import finalizer
from rn_forge.kiln.composition import catalog, cycle
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.constants import CONFIG_PATH
from rn_forge.kiln.modules.core import umbrella
from rn_forge.kiln.modules.core.checks import pin
from rn_forge.kiln.utils import printing

__all__ = ["configure"]

_KILN_WRITES = ("schema_version", "repository.name", "archetype")
_KILN_TABLES = ("kiln", "source", "cli", "lifecycle")
_UNSET = "unset"


def configure(
    prefix: Annotated[
        str, Argument(help="Ask only the keys under this dotted prefix, such as ci.")
    ] = "",
) -> None:
    """Ask for each config key, show what the change touches, and apply it.

    Writes nothing a hand edit of `config.toml` plus `kiln apply` could not.

    Raises:
        AppException: Standard input is not a terminal, the config's
            `[kiln] ref` pins a kiln other than the running one, or an answer
            makes the config invalid.
    """
    root = umbrella.find_root(Path.cwd())
    if not sys.stdin.isatty():
        raise AppException(
            f"configure.needs-terminal: edit {CONFIG_PATH.as_posix()} "
            "and run `kiln apply` instead"
        )
    config = ConfigManager().load(root)
    pin.refuse_other_kiln(config, root)
    committed: dict[str, Any] = DocumentUtils.read(root / CONFIG_PATH)

    changes: dict[str, tuple[Any, Any]] = {}
    for spec in _askable(config.archetype, prefix):
        current = DictUtils.get(committed, spec.path)
        if current is None:
            current = spec.default
        printing.info("{}", spec.description)
        answer = _ask(spec, current)
        if answer != current and not (answer is None and current is None):
            changes[spec.path] = (current, answer)
    if not changes:
        printing.info("no change")
        return

    document = copy.deepcopy(committed)
    for path, (_, answer) in changes.items():
        DictUtils.set(document, path, answer)
    candidate = ConfigManager().validate(document, source=CONFIG_PATH.as_posix())

    for path, (old, new) in changes.items():
        printing.info("{}: {} → {}", path, old, new)
    prepared = cycle.prepare(root, config=candidate)
    touched = [
        change
        for change in prepared.plan.changes
        if change.action not in (Action.UNCHANGED, Action.SKIP)
    ]
    for row in output.change_rows(touched):
        printing.info("{} {} {}", row["key"], row["kind"], row["action"])

    if not printing.confirm("Write config.toml and apply?", default=False):
        return
    footprint = cycle.Footprint(root)
    result = cycle.execute(
        root,
        prepared,
        finalize=finalizer(root, prepared.config, footprint),
        post=lambda: output.fail_on_errors(root),
        footprint=footprint,
    )
    rows = output.change_rows(result.changes)
    output.emit_rows({"root": str(root), "artifacts": rows}, rows)


def _askable(archetype: str, prefix: str) -> list[catalog.OptionSpec]:
    return [
        spec
        for spec in catalog.for_archetype(archetype)
        if _under(spec.path, prefix)
        and spec.kind != "other"
        and "[]" not in spec.path
        and spec.path not in _KILN_WRITES
        and not any(_under(spec.path, table) for table in _KILN_TABLES)
    ]


def _under(path: str, prefix: str) -> bool:
    return not prefix or path == prefix or path.startswith(f"{prefix}.")


def _ask(spec: catalog.OptionSpec, current: Any) -> Any:
    """The answer for *spec*, equal to *current* when Enter keeps it."""
    if spec.kind == "choice":
        choices: Sequence[str] = spec.choices or ()
        if current is None:
            menu = [Choice(value) for value in (*choices, _UNSET)]
            return _unset(ask.choose(spec.path, menu, _UNSET))
        return ask.choose(spec.path, [Choice(value) for value in choices], str(current))
    if spec.kind == "bool":
        return printing.confirm("{}", spec.path, default=bool(current))
    if spec.kind == "list":
        items: list[Any] = current or []
        shown = ", ".join(str(item) for item in items)
        answer = _line(spec.path, shown)
        if answer == shown:
            return current
        return [part.strip() for part in answer.split(",") if part.strip()]
    shown = "" if current is None else str(current)
    while True:
        answer = _line(spec.path, shown)
        if answer == shown:
            return current
        if spec.kind != "int":
            return answer
        try:
            return int(answer)
        except ValueError:
            printing.info("{} is not a whole number", answer)


def _unset(answer: str) -> str | None:
    return None if answer == _UNSET else answer


def _line(question: str, default: str) -> str:
    """One line of text; Enter keeps *default*, which may be empty."""
    return printing.prompt("{}", question, default=default).strip()
