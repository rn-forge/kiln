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
from rn_forge.kiln.migrations import Migrated
from rn_forge.kiln.migrations.base import Context
from rn_forge.kiln.modules.core import cycle, umbrella
from rn_forge.kiln.modules.docs import generate
from rn_forge.kiln.constants import STATE_PATH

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
    return root, KilnConfig.load(root)


MIGRATIONS_DIR = Path(migrations.__file__).parent


def _stubs(
    seen: list[tuple[str, bool]],
) -> tuple[types.SimpleNamespace, types.SimpleNamespace]:
    def stub(name: str) -> types.SimpleNamespace:
        def migrate(context: Context) -> Migrated:
            seen.append((name, context.dry_run))
            return Migrated(written=frozenset({Path(name)}))

        return types.SimpleNamespace(migrate=migrate)

    return stub("one"), stub("two")


def test_the_registry_holds_every_migration_module() -> None:
    names = [module.__name__.rpartition(".")[2] for module in migrations.MIGRATIONS]
    on_disk = {
        path.stem
        for path in MIGRATIONS_DIR.glob("*.py")
        if path.stem not in {"__init__", "base", "relocate"}
    }
    assert len(names) == len(set(names))
    conversions = {
        module.__name__.rpartition(".")[2] for module in migrations.DOCUMENT_CONVERSIONS
    }
    assert set(names) | conversions == on_disk
    for module in (*migrations.MIGRATIONS, *migrations.DOCUMENT_CONVERSIONS):
        assert module.__doc__
        assert "remove" in module.__doc__.lower()


def test_run_protects_every_path_before_it_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repo"
    write_config(root)
    config = KilnConfig.load(root)
    seen: list[tuple[str, bool]] = []
    monkeypatch.setattr(migrations, "MIGRATIONS", _stubs(seen))
    protected: list[set[Path]] = []

    def protect(paths: set[Path]) -> None:
        seen.append(("protect", True))
        protected.append(paths)

    done = migrations.run(root, config, home=tmp_path / "home", protect=protect)
    assert seen == [
        ("one", True),
        ("two", True),
        ("protect", True),
        ("one", False),
        ("two", False),
    ]
    assert protected == [{Path("one"), Path("two")}]
    assert set(done.written) == {Path("one"), Path("two")}


def test_a_dry_run_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repo"
    write_config(root)
    config = KilnConfig.load(root)
    seen: list[tuple[str, bool]] = []
    monkeypatch.setattr(migrations, "MIGRATIONS", _stubs(seen))
    migrations.run(root, config, home=tmp_path / "home", dry_run=True)
    assert seen == [("one", True), ("two", True)]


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

    monkeypatch.setattr(reconcile_module.migrations, "run", run)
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
    [*migrations.MIGRATIONS, *migrations.DOCUMENT_CONVERSIONS],
    ids=lambda module: module.__name__.rsplit(".", 1)[-1],
)
def test_each_migration_retires_on_the_ledger(module: types.ModuleType) -> None:
    name = module.__name__.rsplit(".", 1)[-1]
    prose = " ".join((module.__doc__ or "").split())
    assert prose.endswith(
        f"Remove it once every adopter's `state.json` lists `{name}`."
    )
    assert prose.count("Remove it") == 1
