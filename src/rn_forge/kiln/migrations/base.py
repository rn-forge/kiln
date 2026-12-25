"""The types every migration shares."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from rn_forge.kiln.config import KilnConfig

__all__ = ["Context", "Migrated", "Move", "Writes"]


@dataclass(frozen=True)
class Context:
    """What a migration is given: the repository, its config and `$RNF_HOME`."""

    root: Path
    config: KilnConfig
    home: Path
    dry_run: bool


@dataclass(frozen=True)
class Move:
    """One folder move, as repository-relative POSIX paths."""

    old: str
    new: str


@dataclass(frozen=True)
class Writes:
    """What a migration is about to write, read from the tree as it is."""

    paths: frozenset[Path] = frozenset()
    """Repository-relative files, at where they are before this migration's moves."""
    moves: tuple[Move, ...] = ()


@dataclass(frozen=True)
class Migrated:
    """What a migration did, or under a dry run would do."""

    moves: tuple[Move, ...] = ()
    relinked: tuple[str, ...] = ()
    written: frozenset[Path] = frozenset()
    """Repository-relative paths the migration writes."""
    config: KilnConfig | None = None
    """The config to render in place of the one the migrations were given."""
    commented: tuple[str, ...] = ()
    """Config keys a migration turned back into defaults."""

    def merged(self, other: Migrated) -> Migrated:
        """This outcome followed by *other*'s."""
        return Migrated(
            self.moves + other.moves,
            self.relinked + other.relinked,
            self.written | other.written,
            other.config if other.config is not None else self.config,
            self.commented + other.commented,
        )
