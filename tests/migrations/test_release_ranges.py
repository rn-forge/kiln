"""Tests for rn_forge.kiln.migrations.release_ranges."""

from __future__ import annotations

import dataclasses
import subprocess
from pathlib import Path

import pytest

from rn_forge.commons.exceptions import AppException
from tests.conftest import write_config
from tests.migrations.support import context

from rn_forge.kiln.migrations import release_ranges
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.migrations.base import Migrated, Move

REL = "docs/releases"


def _repo(tmp_path: Path, files: dict[str, str | bytes]) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    return tmp_path


def _text(root: Path, name: str) -> str:
    return (root / name).read_text(encoding="utf-8")


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


def _flat(tmp_path: Path) -> Path:
    return _repo(
        tmp_path,
        {
            f"{REL}/release-0/index.md": "# R0\n",
            f"{REL}/release-3/index.md": "# R3\n",
            f"{REL}/release-12/index.md": "# R12\n",
            f"{REL}/release-12/security.md": "# s\n",
            f"{REL}/index.md": "# i\n",
            f"{REL}/_structure.md": "# s\n",
        },
    )


_MOVES = (
    Move(f"{REL}/release-3", f"{REL}/R1-R10/release-3"),
    Move(f"{REL}/release-12", f"{REL}/R11-R20/release-12"),
)


def test_migrate_moves_flat_releases_into_range_folders(tmp_path: Path) -> None:
    root = _flat(tmp_path)
    kept = {
        name: (root / name).read_bytes()
        for name in (
            f"{REL}/release-0/index.md",
            f"{REL}/index.md",
            f"{REL}/_structure.md",
        )
    }
    result = release_ranges.migrate(context(root, tmp_path))
    assert result.moves == _MOVES
    assert (root / REL / "R11-R20/release-12/security.md").is_file()
    for name, content in kept.items():
        assert (root / name).read_bytes() == content
    assert not (root / REL / "release-3").exists()


def test_migrate_relinks_a_feature_iteration(tmp_path: Path) -> None:
    page = "docs/specs/epics/E1-E10/E1-a/F1.1-b.md"
    root = _repo(
        tmp_path,
        {
            page: "[Release 3](../../../../releases/release-3/index.md)\n",
            f"{REL}/release-3/index.md": "# R3\n",
        },
    )
    release_ranges.migrate(context(root, tmp_path))
    assert _text(root, page) == (
        "[Release 3](../../../../releases/R1-R10/release-3/index.md)\n"
    )


def test_migrate_relinks_the_release_index(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{REL}/index.md": "[12](release-12/index.md)\n[0](release-0/index.md)\n",
            f"{REL}/release-0/index.md": "# R0\n",
            f"{REL}/release-12/index.md": "# R12\n",
        },
    )
    release_ranges.migrate(context(root, tmp_path))
    assert _text(root, f"{REL}/index.md") == (
        "[12](R11-R20/release-12/index.md)\n[0](release-0/index.md)\n"
    )


def test_migrate_adds_a_level_to_links_leaving_a_release(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{REL}/release-12/index.md": (
                "[a](../../adr/ADR-0001.md)\n[b](../release-3/index.md)\n"
            ),
            f"{REL}/release-3/index.md": "# R3\n",
            "docs/adr/ADR-0001.md": "# a\n",
        },
    )
    release_ranges.migrate(context(root, tmp_path))
    assert _text(root, f"{REL}/R11-R20/release-12/index.md") == (
        "[a](../../../adr/ADR-0001.md)\n[b](../../R1-R10/release-3/index.md)\n"
    )


def test_migrate_rewrites_release_paths_in_markdown_only(tmp_path: Path) -> None:
    line = "test -f docs/releases/release-3/index.md\n"
    untouched = (
        "releases/release-0/\nreleases/release-30/\nreleases/release-<n>/\n"
        "https://example.com/x/releases/release-3\n"
    )
    root = _repo(
        tmp_path,
        {
            "docs/guide.md": f"```\n{line}{untouched}```\n",
            "tools/check.py": line,
            f"{REL}/release-3/index.md": "# R3\n",
        },
    )
    release_ranges.migrate(context(root, tmp_path))
    assert _text(root, "docs/guide.md") == (
        "```\ntest -f docs/releases/R1-R10/release-3/index.md\n" + untouched + "```\n"
    )
    assert _text(root, "tools/check.py") == line


def test_migrate_refuses_an_existing_target(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{REL}/release-3/index.md": "# R3\n",
            f"{REL}/R1-R10/release-3/index.md": "# R3\n",
        },
    )
    with pytest.raises(AppException) as raised:
        release_ranges.migrate(context(root, tmp_path))
    assert "docs/releases/release-3" in str(raised.value)
    assert "docs/releases/R1-R10/release-3" in str(raised.value)
    assert (root / REL / "release-3/index.md").is_file()


def test_migrate_is_idempotent(tmp_path: Path) -> None:
    root = _flat(tmp_path)
    release_ranges.migrate(context(root, tmp_path))
    before = _snapshot(root)
    assert release_ranges.migrate(context(root, tmp_path)).moves == ()
    assert _snapshot(root) == before


def test_migrate_dry_run_changes_nothing(tmp_path: Path) -> None:
    root = _flat(tmp_path)
    before = _snapshot(root)
    result = release_ranges.migrate(context(root, tmp_path, dry_run=True))
    assert result.moves == _MOVES
    assert _snapshot(root) == before


def test_migrate_with_no_releases_folder_does_nothing(tmp_path: Path) -> None:
    root = _repo(tmp_path, {"README.md": "# r\n"})
    assert release_ranges.migrate(context(root, tmp_path)) == Migrated()


def test_work_off_does_nothing(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    for name, text in {
        "docs/releases/release-1/index.md": "# Release 1\n",
    }.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    before = sorted((p, p.read_bytes()) for p in root.rglob("*") if p.is_file())
    where = tmp_path / "off-config"
    write_config(where, docs_extra="work = false")
    off = dataclasses.replace(context(root, tmp_path), config=load_config(where))

    planned = release_ranges.writes(off)
    done = release_ranges.migrate(off)

    assert not planned.paths and not planned.moves
    assert not done.moves and not done.written
    assert sorted((p, p.read_bytes()) for p in root.rglob("*") if p.is_file()) == before
