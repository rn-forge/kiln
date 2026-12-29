"""The option catalog: every `config.toml` key, described, from the models.

`for_archetype` walks the model an archetype's config is validated against and
returns one `OptionSpec` per key. `render` writes a config as TOML with each
key's description above it.
"""

from __future__ import annotations

import re
import types
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal, Union, cast, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo
from pydantic_core import to_jsonable_python
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils
from rn_forge.commons.lang.types import JsonValue

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import (
    SECTION_OWNERS,
    ConfigDocument,
    KilnConfig,
    package_module,
    repository_description,
    settings_model,
)
from rn_forge.kiln.constants import CONFIG_PATH, UMBRELLA

__all__ = [
    "CONFIG_HEADER",
    "OptionSpec",
    "for_archetype",
    "render",
    "set_paths",
    "write",
]

CONFIG_HEADER = (
    "The one hand-authored input kiln reads (kiln ADR-0004). Edit this, then run\n"
    f"`kiln apply`. Everything else under {UMBRELLA.as_posix()}/ is kiln's."
)
_UNTYPED = ("cli", "lifecycle")
_DEFAULT_SENTENCE = re.compile(r"(?:^|(?<=\s))Default:\s*(.*)\Z", re.DOTALL)
_KEY_LINE = re.compile(r'^([A-Za-z0-9_-]+|"[^"]*")\s*=')
_HEADER = re.compile(r"^(\[\[?)\s*(.*?)\s*\]\]?\s*$")


@dataclass(frozen=True, slots=True)
class OptionSpec:
    """One `config.toml` key, as the schema describes it."""

    path: str
    """The dotted key; a list of tables' keys are `<list>[].<key>`."""
    module: str
    """The owning module's name; `core` for root keys."""
    description: str
    """What the key means and what `kiln apply` changes when it changes."""
    choices: tuple[str, ...] | None = None
    """The allowed values of a `Literal`, else None."""
    default: JsonValue | None = None
    """The default as a JSON value; None when absent or resolved elsewhere."""
    default_note: str | None = None
    """For a `None` default, how it is resolved elsewhere."""
    kind: str = "other"
    """How `kiln configure` asks it: choice, bool, int, str, list or other."""


def for_archetype(name: str) -> tuple[OptionSpec, ...]:
    """Every option an *name* archetype's `config.toml` takes, in file order."""
    archetypes.load(name)
    specs: list[OptionSpec] = []
    _walk(ConfigDocument, "", "core", SECTION_OWNERS, name, specs)
    return tuple(specs)


def render(config: KilnConfig, *, header: str) -> str:
    """*config* as TOML text: *header*, then each key under its description.

    Only the keys the config's source document set are active; every other key
    is commented out with its default, so it keeps following the running kiln.
    `ci.release`, `repository.description` and the archetype's `module`, when
    unset, are commented out with the value they resolve to.
    """
    resolved: dict[str, Callable[[], str]] = {
        "ci.release": lambda: config.release,
        "archetype.module": lambda: package_module(config),
        "repository.description": lambda: repository_description(config),
    }
    document = _prune(
        config.document.model_dump(by_alias=True, mode="json"), "", resolved
    )
    body = DocumentUtils.dumps(document, ConfigFormat.TOML, multiline_arrays=True)
    index = {spec.path: spec for spec in for_archetype(config.archetype)}
    head = DocumentUtils.dumps({}, ConfigFormat.TOML, header=header)
    active = set_paths(config.document)
    tables = _model_paths(config.document)
    return f"{head}\n{_annotate(body, index, active, tables)}"


def set_paths(model: BaseModel, prefix: str = "") -> set[str]:
    """The dotted paths of the leaf keys *model*'s source document set."""
    paths: set[str] = set()
    for name in model.model_fields_set:
        field = type(model).model_fields[name]
        path = prefix + (field.alias or name)
        value = getattr(model, name)
        if isinstance(value, BaseModel):
            paths |= set_paths(value, f"{path}.")
        else:
            paths.add(path)
    return paths


def _model_paths(model: BaseModel, prefix: str = "") -> set[str]:
    paths: set[str] = set()
    for name, field in type(model).model_fields.items():
        value = getattr(model, name)
        if isinstance(value, BaseModel):
            path = prefix + (field.alias or name)
            paths.add(path)
            paths |= _model_paths(value, f"{path}.")
    return paths


def _is_active(path: str, active: set[str]) -> bool:
    if "[]" in path or path in active:
        return True
    parts = path.split(".")
    return any(".".join(parts[:i]) in active for i in range(1, len(parts)))


def _walk(
    model: type[BaseModel],
    prefix: str,
    module: str,
    owners: Mapping[str, str],
    archetype: str,
    specs: list[OptionSpec],
) -> None:
    for field_name, field in model.model_fields.items():
        key = field.alias or field_name
        path = prefix + key
        owner = owners.get(key, module) if not prefix else module
        inner = _unwrap(field.annotation)
        if path == "archetype":
            inner = settings_model(archetype)
        item = _list_item(inner)
        table = item if item is not None else inner
        if key in _UNTYPED and not prefix:
            specs.append(_spec(path, owner, field, None))
            continue
        if isinstance(table, type) and issubclass(table, BaseModel):
            specs.append(_spec(path, owner, field, table))
            _walk(
                table,
                path + ("[]." if item is not None else "."),
                owner,
                owners,
                archetype,
                specs,
            )
        else:
            specs.append(_spec(path, owner, field, None))


def _spec(
    path: str, module: str, field: FieldInfo, table: type[BaseModel] | None
) -> OptionSpec:
    text = field.description or (table.__doc__ or "" if table else "")
    text = text.strip()
    note: str | None = None
    if found := _DEFAULT_SENTENCE.search(text):
        note = " ".join(found.group(1).split()).rstrip(".")
        text = text[: found.start()].rstrip()
    return OptionSpec(
        path=path,
        module=module,
        description=text,
        choices=_choices(field.annotation),
        default=_default(field) if table is None else None,
        default_note=note,
        kind=_kind(field.annotation),
    )


def _kind(annotation: Any) -> str:
    inner = _unwrap(annotation)
    if get_origin(inner) is Literal:
        return "choice"
    if get_origin(inner) is list:
        items = get_args(inner)
        item = _unwrap(items[0]) if items else None
        scalar = get_origin(item) is Literal or item in (str, int)
        return "list" if scalar else "other"
    for scalar, name in ((bool, "bool"), (int, "int"), (str, "str")):
        if inner is scalar:
            return name
    return "other"


def _unwrap(annotation: Any) -> Any:
    """*annotation* without `Annotated` and without `None` in a union."""
    while get_origin(annotation) is Annotated:
        annotation = get_args(annotation)[0]
    if get_origin(annotation) in (Union, types.UnionType):
        rest = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(rest) == 1:
            return _unwrap(rest[0])
    return annotation


def _list_item(annotation: Any) -> type[BaseModel] | None:
    if get_origin(annotation) is not list:
        return None
    item = _unwrap(get_args(annotation)[0])
    return item if isinstance(item, type) and issubclass(item, BaseModel) else None


def _choices(annotation: Any) -> tuple[str, ...] | None:
    inner = _unwrap(annotation)
    if get_origin(inner) is list:
        inner = _unwrap(get_args(inner)[0])
    if get_origin(inner) is Literal:
        return tuple(str(arg) for arg in get_args(inner))
    return None


def _default(field: FieldInfo) -> JsonValue | None:
    if field.is_required():
        return None
    value = field.get_default(call_default_factory=True)
    if isinstance(value, BaseModel):
        return None
    return to_jsonable_python(value)


def _prune(
    value: Any,
    path: str,
    resolved: Mapping[str, Callable[[], str]],
) -> Any:
    """*value* without its `None` keys, except those *resolved* fills in."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, child in cast(dict[str, Any], value).items():
            child_path = f"{path}.{key}" if path else key
            if child is None:
                if child_path in resolved:
                    out[key] = resolved[child_path]()
                continue
            out[key] = _prune(child, child_path, resolved)
        # Scalars before tables, so the text does not depend on key order.
        return dict(sorted(out.items(), key=lambda item: _is_table(item[1])))
    if isinstance(value, list):
        return [_prune(item, f"{path}[]", resolved) for item in cast(list[Any], value)]
    return value


def _is_table(value: Any) -> bool:
    if isinstance(value, list):
        items = cast(list[Any], value)
        return bool(items) and all(isinstance(item, dict) for item in items)
    return isinstance(value, dict)


def _annotate(
    body: str,
    index: Mapping[str, OptionSpec],
    active: set[str],
    tables: set[str],
) -> str:
    """Put each key's description above it in the TOML *body*."""
    lines: list[str] = []
    table = ""
    in_list = False
    seen: set[str] = set()
    for line in body.splitlines():
        header = _HEADER.match(line)
        if header:
            table = _dotted(header.group(2))
            in_list = header.group(1) == "[["
            first = table not in seen
            seen.add(table)
            spec = index.get(table)
            if spec is not None and first:
                lines.extend(_comment(spec))
            live = in_list or table in tables or _is_active(table, active)
            lines.append(line if live else f"# {line}")
            continue
        key = _KEY_LINE.match(line)
        if key is None:
            lines.append(line)
            continue
        path = _join(table, key.group(1).strip('"'), in_list=in_list)
        spec = index.get(path)
        if spec is not None:
            if lines and lines[-1] and not lines[-1].startswith("["):
                lines.append("")
            lines.extend(_comment(spec))
        lines.append(line if _is_active(path, active) else f"# {line}")
    return "\n".join(lines) + "\n"


def _join(table: str, key: str, *, in_list: bool) -> str:
    if not table:
        return key
    return f"{table}[].{key}" if in_list else f"{table}.{key}"


def _dotted(header: str) -> str:
    return ".".join(part.strip().strip('"') for part in header.split("."))


def _comment(spec: OptionSpec) -> list[str]:
    lines = spec.description.splitlines()
    if spec.choices:
        lines.append(
            "One of: " + ", ".join(f'"{choice}"' for choice in spec.choices) + "."
        )
    if spec.default is not None:
        lines.append(f"Default: {_literal(spec.default)}.")
    elif spec.default_note:
        lines.append(f"Default: {spec.default_note}.")
    return [f"# {line}" if line else "#" for line in lines]


def _literal(value: JsonValue) -> str:
    """*value* as TOML source."""
    if isinstance(value, dict):
        return "{}" if not value else str(value)
    text = DocumentUtils.dumps({"x": value}, ConfigFormat.TOML)
    return text.removeprefix("x = ").strip()


def write(directory: Path, config: KilnConfig) -> None:
    """Write *config* as `directory`'s committed `config.toml`, with kiln's header."""
    config_path = directory / CONFIG_PATH
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(render(config, header=CONFIG_HEADER), encoding="utf-8")
