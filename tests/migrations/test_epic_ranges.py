"""Tests for rn_forge.kiln.migrations.epic_ranges."""

from __future__ import annotations

import dataclasses
import json
import subprocess
from pathlib import Path

import pytest

from rn_forge.commons.exceptions import AppException
from tests.conftest import write_config
from tests.migrations.support import context

from rn_forge.kiln.migrations import epic_ranges
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.migrations.base import Move
from rn_forge.kiln.constants import STATE_PATH

EPICS = "docs/specs/epics"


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


def test_migrate_moves_flat_epics_into_range_folders(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/index.md": "# E3\n",
            f"{EPICS}/E3-x/_briefs/S3.1.1.md": "# b\n",
            f"{EPICS}/E12-y/index.md": "# E12\n",
            f"{EPICS}/notes/a.md": "# n\n",
            f"{EPICS}/index.md": "# i\n",
        },
    )
    result = epic_ranges.migrate(context(root, tmp_path))
    assert result.moves == (
        Move(f"{EPICS}/E3-x", f"{EPICS}/E1-E10/E3-x"),
        Move(f"{EPICS}/E12-y", f"{EPICS}/E11-E20/E12-y"),
    )
    assert (root / EPICS / "E1-E10/E3-x/_briefs/S3.1.1.md").is_file()
    assert (root / EPICS / "E11-E20/E12-y/index.md").is_file()
    assert (root / EPICS / "notes/a.md").is_file()
    assert (root / EPICS / "index.md").is_file()
    assert not (root / EPICS / "E3-x").exists()


def test_migrate_keeps_links_inside_an_epic(tmp_path: Path) -> None:
    page = "[a](index.md) [b](_briefs/S3.1.1.md) [c](F3.2-b.md#s321-c)\n"
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/F3.1-a.md": page,
            f"{EPICS}/E3-x/index.md": "# E3\n",
        },
    )
    epic_ranges.migrate(context(root, tmp_path))
    assert _text(root, f"{EPICS}/E1-E10/E3-x/F3.1-a.md") == page


def test_migrate_adds_a_level_to_links_leaving_an_epic(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/F3.1-a.md": (
                "[r](../../../releases/release-1/index.md)\n"
                "[a](../../../adr/ADR-0001.md)\n"
            ),
        },
    )
    epic_ranges.migrate(context(root, tmp_path))
    assert _text(root, f"{EPICS}/E1-E10/E3-x/F3.1-a.md") == (
        "[r](../../../../releases/release-1/index.md)\n"
        "[a](../../../../adr/ADR-0001.md)\n"
    )


def test_migrate_relinks_between_epics(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/index.md": "[o](../E12-y/index.md)\n",
            f"{EPICS}/E12-y/index.md": "# E12\n",
        },
    )
    epic_ranges.migrate(context(root, tmp_path))
    assert (
        _text(root, f"{EPICS}/E1-E10/E3-x/index.md")
        == "[o](../../E11-E20/E12-y/index.md)\n"
    )


def test_migrate_relinks_pages_outside_the_epics(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/F3.1-a.md": "# a\n",
            f"{EPICS}/E3-x/index.md": "# i\n",
            "docs/adr/ADR-0001.md": "[a](../specs/epics/E3-x/F3.1-a.md#anchor)\n",
            "docs/reference/r.md": "[e3]: ../specs/epics/E3-x/index.md\n",
        },
    )
    epic_ranges.migrate(context(root, tmp_path))
    assert _text(root, "docs/adr/ADR-0001.md") == (
        "[a](../specs/epics/E1-E10/E3-x/F3.1-a.md#anchor)\n"
    )
    assert _text(root, "docs/reference/r.md") == (
        "[e3]: ../specs/epics/E1-E10/E3-x/index.md\n"
    )


def test_migrate_leaves_external_anchor_and_fenced_links(tmp_path: Path) -> None:
    adr = "[x](https://example.com/specs/epics/E3-x/) [y](#e3-x)\n"
    epic = "# E3\n\n```md\n[o](../E12-y/index.md)\n```\n"
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/index.md": epic,
            f"{EPICS}/E12-y/index.md": "# E12\n",
            "docs/adr/ADR-0001.md": adr,
        },
    )
    epic_ranges.migrate(context(root, tmp_path))
    assert _text(root, "docs/adr/ADR-0001.md") == adr
    assert _text(root, f"{EPICS}/E1-E10/E3-x/index.md") == epic


def test_migrate_rewrites_repo_paths_in_any_file(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/F3.1-a.md": "# a\n",
            "tools/x.py": 'P = "docs/specs/epics/E3-x/F3.1-a.md"\n',
            "docs/runbooks/r.md": ("```\ndocs/specs/epics/E3-x/F3.1-a.md\n```\n"),
            "docs/other.txt": (
                "specs/epics/E3-xyz/ specs/epics/E3-x-old epics/E<n>-<slug>/\n"
            ),
        },
    )
    epic_ranges.migrate(context(root, tmp_path))
    assert _text(root, "tools/x.py") == (
        'P = "docs/specs/epics/E1-E10/E3-x/F3.1-a.md"\n'
    )
    assert _text(root, "docs/runbooks/r.md") == (
        "```\ndocs/specs/epics/E1-E10/E3-x/F3.1-a.md\n```\n"
    )
    assert _text(root, "docs/other.txt") == (
        "specs/epics/E3-xyz/ specs/epics/E3-x-old epics/E<n>-<slug>/\n"
    )


def test_migrate_skips_managed_and_binary_files(tmp_path: Path) -> None:
    def state(kind: str) -> str:
        entry = {
            "kind": kind,
            "path": "docs/specs/_structure.md",
        }
        return json.dumps(
            {
                "entries": {"docs/specs/_structure.md": entry},
                "metadata": {},
                "schema_version": 1,
            }
        )

    text = "see specs/epics/E3-x/\n"
    files: dict[str, str | bytes] = {
        f"{EPICS}/E3-x/index.md": "# E3\n",
        "docs/specs/_structure.md": text,
        "docs/blob.bin": b"\xff\xfe\x00",
        STATE_PATH.as_posix(): state("managed"),
    }
    root = _repo(tmp_path / "a", files)
    epic_ranges.migrate(context(root, tmp_path))
    assert _text(root, "docs/specs/_structure.md") == text
    assert (root / "docs/blob.bin").read_bytes() == b"\xff\xfe\x00"

    files[STATE_PATH.as_posix()] = state("seeded")
    root = _repo(tmp_path / "b", files)
    epic_ranges.migrate(context(root, tmp_path))
    assert _text(root, "docs/specs/_structure.md") == ("see specs/epics/E1-E10/E3-x/\n")


def test_migrate_refuses_an_existing_target(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/index.md": "# E3\n",
            f"{EPICS}/E1-E10/E3-x/index.md": "# E3\n",
        },
    )
    with pytest.raises(AppException) as raised:
        epic_ranges.migrate(context(root, tmp_path))
    assert f"{EPICS}/E3-x" in str(raised.value)
    assert f"{EPICS}/E1-E10/E3-x" in str(raised.value)
    assert (root / EPICS / "E3-x/index.md").is_file()


def test_migrate_is_idempotent(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/index.md": "[o](../E12-y/index.md)\n",
            f"{EPICS}/E12-y/index.md": "# E12\n",
            "docs/adr/ADR-0001.md": "[a](../specs/epics/E3-x/index.md)\n",
        },
    )
    epic_ranges.migrate(context(root, tmp_path))
    before = _snapshot(root)
    second = epic_ranges.migrate(context(root, tmp_path))
    assert second.moves == ()
    assert second.relinked == ()
    assert _snapshot(root) == before


def test_migrate_dry_run_changes_nothing(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/index.md": "[o](../E12-y/index.md)\n",
            f"{EPICS}/E12-y/index.md": "# E12\n",
            "docs/adr/ADR-0001.md": "[a](../specs/epics/E3-x/index.md)\n",
        },
    )
    before = _snapshot(root)
    planned = epic_ranges.migrate(context(root, tmp_path, dry_run=True))
    assert _snapshot(root) == before
    assert planned.moves
    assert planned.relinked
    assert epic_ranges.migrate(context(root, tmp_path)) == planned


def test_migrate_with_no_epics_folder_does_nothing(tmp_path: Path) -> None:
    root = _repo(tmp_path, {"docs/index.md": "# i\n"})
    assert epic_ranges.migrate(context(root, tmp_path)).moves == ()


def test_a_symlink_into_a_moved_folder_is_left_alone(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            f"{EPICS}/E3-x/index.md": "# E3\n",
            f"{EPICS}/E3-x/F3.1-a.md": "[r](../../../releases/release-1/index.md)\n",
        },
    )
    link = root / "docs/link.md"
    link.symlink_to("specs/epics/E3-x/F3.1-a.md")

    epic_ranges.migrate(context(root, tmp_path))

    assert link.readlink() == Path("specs/epics/E3-x/F3.1-a.md")


def test_work_off_does_nothing(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    for name, text in {
        "docs/specs/epics/E1-x/index.md": "# E1 — X\n",
    }.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    before = sorted((p, p.read_bytes()) for p in root.rglob("*") if p.is_file())
    where = tmp_path / "off-config"
    write_config(where, docs_extra="work = false")
    off = dataclasses.replace(context(root, tmp_path), config=load_config(where))

    planned = epic_ranges.writes(off)
    done = epic_ranges.migrate(off)

    assert not planned.paths and not planned.moves
    assert not done.moves and not done.written
    assert sorted((p, p.read_bytes()) for p in root.rglob("*") if p.is_file()) == before
