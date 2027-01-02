"""Tests for the migrations registry and `run`."""

from __future__ import annotations

import importlib
import inspect
import subprocess
import types
from pathlib import Path

import pytest
from tests.conftest import write_config

from rn_forge.kiln import migrations
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.migrations.base import Migrated
from rn_forge.kiln.migrations.base import Context, Writes
from rn_forge.kiln.modules.core import umbrella
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.docs import generate
from rn_forge.kiln.constants import STATE_PATH
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.migrations import (
    runner,
    conversions,
)

reconcile_module = importlib.import_module("rn_forge.kiln.commands.reconcile")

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
    write_config(root)
    files = {
        "docs/specs/index.md": (
            "# Specs\n\n<!-- BEGIN derived board -->\n<!-- END derived board -->\n"
        ),
        f"{EPICS}/E1-E10/E1-x/index.md": "# E1\n\n" + TABLE + "| **State** | New |\n",
        f"{EPICS}/E1-E10/E1-x/F1.1-a.md": FEATURE,
        f"{EPICS}/E12-y/index.md": "# E12\n",
        "README.md": f"[e]({EPICS}/E12-y/index.md)\n",
        STATE_PATH.as_posix(): STATE,
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root, load_config(root)


MIGRATIONS_DIR = Path(migrations.__file__).parent


def _stubs(
    seen: list[tuple[str, bool | str]],
) -> tuple[types.SimpleNamespace, types.SimpleNamespace]:
    def stub(name: str) -> types.SimpleNamespace:
        def migrate(context: Context) -> Migrated:
            seen.append((name, context.dry_run))
            return Migrated(written=frozenset({Path(name)}))

        def writes(context: Context) -> Writes:
            seen.append(("writes", name))
            return Writes(frozenset({Path(name)}))

        return types.SimpleNamespace(migrate=migrate, writes=writes)

    return stub("one"), stub("two")


def test_the_registry_holds_every_migration_module() -> None:
    names = [module.__name__.rpartition(".")[2] for module in runner.MIGRATIONS]
    on_disk = {
        path.stem
        for path in MIGRATIONS_DIR.glob("*.py")
        if path.stem not in {"__init__", "base", "conversions", "relocate", "runner"}
    }
    assert len(names) == len(set(names))
    converted = {
        module.__name__.rpartition(".")[2]
        for module in conversions.DOCUMENT_CONVERSIONS
    }
    assert set(names) | converted == on_disk
    for module in (*runner.MIGRATIONS, *conversions.DOCUMENT_CONVERSIONS):
        assert module.__doc__
        assert "remove" in module.__doc__.lower()
    for module in runner.MIGRATIONS:
        assert callable(getattr(module, "writes", None)), module.__name__


def test_run_holds_each_migrations_writes_before_running_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repo"
    write_config(root)
    config = load_config(root)
    seen: list[tuple[str, bool | str]] = []
    monkeypatch.setattr(runner, "MIGRATIONS", _stubs(seen))
    footprint = cycle.Footprint(root)

    done = runner.run(root, config, home=tmp_path / "home", footprint=footprint)

    assert seen == [
        ("writes", "one"),
        ("one", False),
        ("writes", "two"),
        ("two", False),
    ]
    assert footprint.paths == {Path("one"), Path("two")}
    assert set(done.written) == {Path("one"), Path("two")}


def test_a_dry_run_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repo"
    write_config(root)
    config = load_config(root)
    seen: list[tuple[str, bool | str]] = []
    monkeypatch.setattr(runner, "MIGRATIONS", _stubs(seen))
    footprint = cycle.Footprint(root)
    runner.run(root, config, home=tmp_path / "home", dry_run=True, footprint=footprint)
    assert seen == [("one", True), ("two", True)]
    assert footprint.paths == set()


def test_reconcile_runs_the_migrations_once_before_planning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, config = _repo(tmp_path)
    calls: list[str] = []

    def run(*args: object, **kwargs: object) -> Migrated:
        calls.append("run")
        return Migrated()

    def prepare(*args: object, **kwargs: object) -> object:
        calls.append("prepare")
        raise StopIteration

    monkeypatch.setattr(reconcile_module.runner, "run", run)
    monkeypatch.setattr(reconcile_module.cycle, "prepare", prepare)
    with pytest.raises(StopIteration):
        reconcile_module.reconcile(root, config)
    assert calls == ["run", "prepare"]


def test_migration_code_lives_only_in_the_migrations_package() -> None:
    assert not hasattr(umbrella, "legacy")
    assert not hasattr(umbrella, "LEGACY_CODE")
    assert not hasattr(cycle, "_without_converted")
    assert not hasattr(generate, "_with_fence")
    assert "home" not in inspect.signature(cycle.prepare).parameters
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("rn_forge.kiln.modules.docs.work.ranges")


@pytest.mark.parametrize(
    "module",
    [*runner.MIGRATIONS, *conversions.DOCUMENT_CONVERSIONS],
    ids=lambda module: module.__name__.rsplit(".", 1)[-1],
)
def test_each_migration_retires_on_the_ledger(module: types.ModuleType) -> None:
    name = module.__name__.rsplit(".", 1)[-1]
    prose = " ".join((module.__doc__ or "").split())
    assert prose.endswith(
        f"Remove it once every adopter's `state.json` lists `{name}`."
    )
    assert prose.count("Remove it") == 1
