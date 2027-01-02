"""The raw-document conversions, run in order before a config is validated."""

from __future__ import annotations

from collections.abc import Mapping
from types import ModuleType
from typing import Any

from rn_forge.kiln.migrations import flat_archetype, lifecycle_flag, unused_keys

__all__ = ["DOCUMENT_CONVERSIONS", "convert"]

DOCUMENT_CONVERSIONS: tuple[ModuleType, ...] = (
    flat_archetype,
    unused_keys,
    lifecycle_flag,
)


def convert(document: Mapping[str, Any]) -> dict[str, Any]:
    """Run every raw-document conversion on *document*, in order, before it is validated."""
    converted = dict(document)
    for conversion in DOCUMENT_CONVERSIONS:
        converted = conversion.convert(converted)
    return converted
