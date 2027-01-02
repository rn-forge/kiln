"""Shared builders for the migration tests."""

from __future__ import annotations

from pathlib import Path

from tests.conftest import write_config

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.migrations.base import Context
from rn_forge.kiln.composition.manager import load as load_config


def config(tmp_path: Path) -> KilnConfig:
    """A config written outside the repository under test."""
    where = tmp_path.parent / f"{tmp_path.name}-config"
    write_config(where)
    return load_config(where)


def context(root: Path, tmp_path: Path, *, dry_run: bool = False) -> Context:
    """A migration context for *root*, with an empty `$RNF_HOME`."""
    return Context(
        root, config(tmp_path), tmp_path.parent / f"{tmp_path.name}-home", dry_run
    )
