"""Tests for rn_forge.kiln.migrations.legacy_tree."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests.migrations.support import context

from rn_forge.kiln.migrations import legacy_tree
from rn_forge.kiln.modules.core.cycle import CycleRefused


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_a_legacy_kiln_tree_is_refused_and_nothing_is_written(tmp_path: Path) -> None:
    repo = tmp_path / "legacy"
    tree = repo / ".rn-forge" / "kiln"
    tree.mkdir(parents=True)
    (tree / "state.json").write_text(json.dumps({"entries": {}}), encoding="utf-8")
    before = _snapshot(repo)

    with pytest.raises(CycleRefused) as caught:
        legacy_tree.migrate(context(repo, tmp_path))
    assert [finding.code for finding in caught.value.findings] == ["legacy.kiln-state"]
    assert _snapshot(repo) == before


def test_a_legacy_tree_under_rnf_home_is_refused(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    home = tmp_path.parent / f"{tmp_path.name}-home"
    (home / "kiln").mkdir(parents=True)
    (home / "kiln" / "config.toml").write_text("[kiln]\n", encoding="utf-8")
    with pytest.raises(CycleRefused, match="legacy.kiln-state"):
        legacy_tree.migrate(context(repo, tmp_path))


def test_a_tree_that_declares_a_schema_version_is_accepted(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    tree = repo / ".rn-forge" / "kiln"
    tree.mkdir(parents=True)
    (tree / "config.toml").write_text("schema_version = 1\n", encoding="utf-8")
    assert legacy_tree.migrate(context(repo, tmp_path)).written == frozenset()
