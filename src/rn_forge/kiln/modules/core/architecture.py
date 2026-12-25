"""The catalogue of kiln's architecture records: IDs, titles and when each applies."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from rn_forge.kiln.config import KilnConfig, backend_row

__all__ = ["RECORDS", "Record", "records_for"]


@dataclass(frozen=True, slots=True)
class Record:
    """One architecture record: its ID, title and the configs it applies to."""

    id: str
    title: str
    applies: Callable[[KilnConfig], bool]


def _framework_edge(config: KilnConfig) -> bool:
    row = backend_row(config)
    return row is not None and row.framework_edge


def _client(config: KilnConfig) -> bool:
    row = backend_row(config)
    return bool(config.manifest.frontend) and row is not None and row.client


RECORDS: tuple[Record, ...] = (
    Record(
        "ARCH-0001",
        "Dependencies point inward; I/O lives at the edges",
        lambda config: config.manifest.layout in ("single", "web"),
    ),
    Record(
        "ARCH-0002",
        "Errors, settings and logs each cross one boundary",
        lambda config: config.manifest.layout in ("single", "web"),
    ),
    Record(
        "ARCH-0003",
        "A library's surface is explicit and inert",
        lambda config: config.manifest.layout == "workspace",
    ),
    Record(
        "ARCH-0004",
        "HTTP is an adapter at the edge",
        _framework_edge,
    ),
    Record(
        "ARCH-0005",
        "The API schema is the contract between backend and frontend",
        _client,
    ),
    Record(
        "ARCH-0006",
        "Commands are a package, one module per command or group",
        lambda config: (
            config.document.cli is not None and config.manifest.layout != "workspace"
        ),
    ),
)


def records_for(config: KilnConfig) -> tuple[Record, ...]:
    """The records that apply to *config*, in `RECORDS` order."""
    return tuple(record for record in RECORDS if record.applies(config))
