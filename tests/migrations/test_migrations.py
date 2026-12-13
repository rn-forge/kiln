"""Tests for the migrations registry and `run`."""

from __future__ import annotations

import importlib
import inspect
import subprocess
from pathlib import Path

import pytest
from tests.conftest import write_config

from rn_forge.kiln import migrations
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.migrations import (
    block_entries,
    derived_fences,
    epic_ranges,
    legacy_tree,
)
from rn_forge.kiln.modules.core import cycle, umbrella
from rn_forge.kiln.modules.docs import generate

apply = importlib.import_module("rn_forge.kiln.commands.apply")

EPICS = "docs/specs/epics"
TABLE = "|  |  |\n| -- | -- |\n"
FEATURE = (
    "# F1.1 — A\n\n" + TABLE + "| **State** | New |\n| **Parent** | E1 |\n"
    "| **Predecessors** | none |\n"
)
STATE = (
    '{"entries": {".importlinter": {"path": ".importlinter", '
    '"kind": "managed", "content_hash": "x"}}, "schema_version": "1"}\n'
)


def _repo(tmp_path: Path) -> tuple[Path, KilnConfig]:
    root = tmp_path / "repo"
    write_config(root, docs="mkdocs")
    files = {
        "docs/specs/index.md": (
            "# Specs\n\n<!-- BEGIN derived board -->\n<!-- END derived board -->\n"
        ),
        f"{EPICS}/E1-E10/E1-x/index.md": "# E1\n\n" + TABLE + "| **State** | New |\n",
        f"{EPICS}/E1-E10/E1-x/F1.1-a.md": FEATURE,
        f"{EPICS}/E12-y/index.md": "# E12\n",
        "README.md": f"[e]({EPICS}/E12-y/index.md)\n",
        ".rn-forge/kiln/state.json": STATE,
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root, KilnConfig.load(root)


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


def test_the_registry_runs_each_migration_in_order() -> None:
    assert migrations.MIGRATIONS == (
        legacy_tree,
        epic_ranges,
        derived_fences,
        block_entries,
    )
    for module in migrations.MIGRATIONS:
        assert module.__doc__
        assert "remove" in module.__doc__.lower()


def test_run_protects_every_path_before_it_writes(tmp_path: Path) -> None:
    root, config = _repo(tmp_path)
    before = _snapshot(root)
    seen: list[set[Path]] = []

    def protect(paths: set[Path]) -> None:
        assert _snapshot(root) == before
        seen.append(paths)

    migrations.run(root, config, home=tmp_path / "home", protect=protect)
    assert seen == [
        {
            Path(EPICS),
            Path("README.md"),
            Path(f"{EPICS}/E1-E10/E1-x/F1.1-a.md"),
            Path(f"{EPICS}/E1-E10/E1-x/index.md"),
            umbrella.STATE_PATH,
        }
    ]
    assert _snapshot(root) != before


def test_a_dry_run_writes_nothing(tmp_path: Path) -> None:
    root, config = _repo(tmp_path)
    before = _snapshot(root)
    done = migrations.run(root, config, home=tmp_path / "home", dry_run=True)
    assert [(m.old, m.new) for m in done.moves] == [
        (f"{EPICS}/E12-y", f"{EPICS}/E11-E20/E12-y")
    ]
    assert _snapshot(root) == before


def test_reconcile_runs_the_migrations_once_before_planning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, config = _repo(tmp_path)
    calls: list[str] = []

    def run(*args: object, **kwargs: object) -> migrations.Migrated:
        calls.append("run")
        return migrations.Migrated()

    def prepare(*args: object, **kwargs: object) -> object:
        calls.append("prepare")
        raise StopIteration

    monkeypatch.setattr(apply.migrations, "run", run)
    monkeypatch.setattr(apply.cycle, "prepare", prepare)
    with pytest.raises(StopIteration):
        apply.reconcile(root, config)
    assert calls == ["run", "prepare"]


def test_migration_code_lives_only_in_the_migrations_package() -> None:
    assert not hasattr(umbrella, "legacy")
    assert not hasattr(umbrella, "LEGACY_CODE")
    assert not hasattr(cycle, "_without_converted")
    assert not hasattr(generate, "_with_fence")
    assert "home" not in inspect.signature(cycle.prepare).parameters
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("rn_forge.kiln.modules.docs.work.ranges")
