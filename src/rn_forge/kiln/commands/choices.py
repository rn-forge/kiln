"""What `kiln new` refuses among the values its flags and `--config` choose."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.composition.registry import builtin
from rn_forge.kiln.migrations.conversions import convert
from rn_forge.kiln.modules.node.frontends import FRONTENDS

__all__ = ["FLAG_NAMES", "flag_layer", "refuse_unsupported"]

# `new`'s config-setting flags: every one of them must be backed by a
# registered module's `Option`, verified by `tests/commands/test_new_flags.py`.
FLAG_NAMES = ("archetype", "backend", "frontend")


def refuse_unsupported(
    frontend: str | None, start: Mapping[str, Any] | None = None
) -> None:
    """Refuse a frontend kiln cannot create, whatever `--allow-untested` says.

    The value checked is *frontend* (`--frontend`), else the one in *start*, the
    `--config` file. A value kiln does not know is left to the validation.

    Raises:
        AppException: `new.frontend-unsupported`.
    """
    value = frontend if frontend is not None else _from_start(start, "frontend")
    if not isinstance(value, str) or value not in FRONTENDS:
        return
    if FRONTENDS[value].scaffold:
        return
    source = " (from --config)" if frontend is None else ""
    raise AppException(
        "new.frontend-unsupported: kiln cannot create an app with the frontend "
        "{}{} — it can create: {}",
        value,
        source,
        ", ".join(name for name, row in FRONTENDS.items() if row.scaffold),
    )


def flag_layer(
    *,
    archetype: str,
    manifest: archetypes.Archetype,
    allow_untested: bool,
    backend: str | None = None,
    frontend: str | None = None,
    start: Mapping[str, Any] | None = None,
) -> dict[str, object]:
    """The dotted-key mapping `new`'s flags set, refusing an untested value.

    The value checked for `backend` and `frontend` is the flag, else the one in
    *start*, the `--config` file.

    `backend`/`frontend` are omitted from the map entirely when `None`, so a
    config value or the archetype's own default survives an omitted CLI
    selector.

    Raises:
        AppException: A value is untested and *allow_untested* is not set.
    """
    all_options = {
        option.flag: option
        for module in builtin().modules
        for option in module.options()
    }
    provided: dict[str, str | None] = {
        "archetype": archetype,
        "backend": backend,
        "frontend": frontend,
    }
    untested: list[str] = []
    flags: dict[str, object] = {}
    for flag_name in FLAG_NAMES:
        value = provided[flag_name]
        hidden = [] if allow_untested else manifest.untested.get(flag_name, [])
        if value is None:
            configured = _from_start(start, flag_name)
            if isinstance(configured, str) and configured in hidden:
                untested.append(f"{flag_name}={configured} from --config")
            continue
        if value in hidden:
            untested.append(f"--{flag_name}={value}")
            continue
        option = all_options[flag_name]
        key = option.key.replace("<archetype>", archetype)
        DictUtils.set(flags, key, value)
    if untested:
        raise AppException(
            "untested value(s) {} — pass --allow-untested to proceed",
            ", ".join(untested),
        )
    return flags


def _from_start(start: Mapping[str, Any] | None, name: str) -> object:
    """`[archetype] <name>` in *start*, converted as `ConfigManager.resolve` does."""
    if start is None:
        return None
    return DictUtils.get(convert(start), f"archetype.{name}")
