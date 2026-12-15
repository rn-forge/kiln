"""Drop the config keys kiln no longer reads.

`ci.provider`, `ci.hooks.docs`, `ci.sonar_organization`, `docs.profile`,
`docs.external_url` and the web-api `archetype.admin_ui` are gone. The
conversion runs on the raw document before it is validated, so a `config.toml`
that still writes one at its default loads, and `kiln apply` writes it back
without it. One set to anything else is refused.

Remove it once every adopter has run `kiln apply` or `kiln upgrade` with a kiln
that has it: that run writes the file without the keys, so the conversion finds
nothing to do.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from rn_forge.commons.exceptions import AppException

__all__ = ["convert"]

_ABSENT = object()

_RETIRED: tuple[tuple[tuple[str, ...], object], ...] = (
    (("ci", "provider"), "github"),
    (("ci", "hooks", "docs"), []),
    (("ci", "sonar_organization"), _ABSENT),
    (("archetype", "admin_ui"), False),
    (("docs", "profile"), "mkdocs"),
    (("docs", "external_url"), ""),
)


def convert(document: Mapping[str, Any]) -> dict[str, Any]:
    """*document* without the retired keys left at their default; refuses one set otherwise."""
    converted = dict(document)
    for path, unset in _RETIRED:
        converted = _drop(converted, path, unset, path)
    return converted


def _drop(
    table: Mapping[str, Any],
    path: tuple[str, ...],
    unset: object,
    whole: tuple[str, ...],
) -> dict[str, Any]:
    head, *rest = path
    result = dict(table)
    if head not in result:
        return result
    value = result[head]
    if rest:
        if isinstance(value, Mapping):
            pruned = _drop(cast(Mapping[str, Any], value), tuple(rest), unset, whole)
            if pruned or len(whole) == 2:
                result[head] = pruned
            else:
                del result[head]
        return result
    if unset is _ABSENT or value != unset:
        raise AppException(
            "{}: {} is no longer a setting (it was {!r}); remove it",
            "config.toml",
            ".".join(whole),
            value,
        )
    del result[head]
    return result
