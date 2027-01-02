"""Tests for rn_forge.kiln.migrations.block_entries."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.fs.state import StateStore
from rn_forge.commons.generation import Action, ArtifactKind, StateEntry
from tests.migrations.support import context

from rn_forge.kiln.constants import ArchetypeName, STATE_PATH
from rn_forge.kiln.migrations import (
    block_entries,
    runner,
)
from rn_forge.kiln.modules.core import umbrella
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.manager import load as load_config

IMPORTLINTER_KEY = ".importlinter#rn-forge kiln"


def _store(root: Path) -> StateStore[StateEntry]:
    return StateStore(
        root / STATE_PATH,
        entry_type=StateEntry,
        schema_version=umbrella.STATE_SCHEMA_VERSION,
    )


def _entry(path: str, kind: ArtifactKind) -> StateEntry:
    return StateEntry(path=path, kind=kind, content_hash="x")


def test_a_converted_entry_is_forgotten(tmp_path: Path) -> None:
    store = _store(tmp_path)
    block = _entry(".gitignore", ArtifactKind.BLOCK)
    taskfile = _entry("Taskfile.yml", ArtifactKind.MANAGED)
    store.replace_all(
        {
            ".importlinter": _entry(".importlinter", ArtifactKind.MANAGED),
            ".gitignore#rn-forge kiln": block,
            "Taskfile.yml": taskfile,
        }
    )
    done = block_entries.migrate(context(tmp_path, tmp_path))
    assert done.written == {STATE_PATH}
    assert store.load() == {".gitignore#rn-forge kiln": block, "Taskfile.yml": taskfile}


def test_a_dry_run_leaves_the_state_alone(tmp_path: Path) -> None:
    _store(tmp_path).replace_all(
        {".importlinter": _entry(".importlinter", ArtifactKind.MANAGED)}
    )
    before = (tmp_path / STATE_PATH).read_bytes()
    done = block_entries.migrate(context(tmp_path, tmp_path, dry_run=True))
    assert done.written == {STATE_PATH}
    assert (tmp_path / STATE_PATH).read_bytes() == before


def test_nothing_to_forget_writes_nothing(tmp_path: Path) -> None:
    assert block_entries.migrate(context(tmp_path, tmp_path)).written == frozenset()
    _store(tmp_path).replace_all(
        {"Taskfile.yml": _entry("Taskfile.yml", ArtifactKind.MANAGED)}
    )
    assert block_entries.migrate(context(tmp_path, tmp_path)).written == frozenset()


def test_the_state_metadata_is_kept(tmp_path: Path) -> None:
    path = tmp_path / STATE_PATH
    StateStore(
        path,
        entry_type=StateEntry,
        schema_version=umbrella.STATE_SCHEMA_VERSION,
        metadata={"kiln_version": "1"},
    ).replace_all({".importlinter": _entry(".importlinter", ArtifactKind.MANAGED)})
    block_entries.migrate(context(tmp_path, tmp_path))
    assert _store(tmp_path).metadata == {"kiln_version": "1"}


def test_fenced_file_with_old_state_converts_under_force(repo, tmp_path: Path) -> None:
    root = repo(archetype=ArchetypeName.PYTHON_APP)
    cycle.apply(root)
    store = _store(root)
    entries = store.load()
    del entries[IMPORTLINTER_KEY]
    entries[".importlinter"] = _entry(".importlinter", ArtifactKind.MANAGED)
    store.replace_all(entries)

    runner.run(root, load_config(root), home=tmp_path / "home")
    by_key = {change.key: change.action for change in cycle.plan(root).changes}
    assert by_key[IMPORTLINTER_KEY] is Action.CONFLICT
    assert ".importlinter" not in by_key

    cycle.apply(root, force=[".importlinter"])
    text = (root / ".importlinter").read_text(encoding="utf-8")
    assert text.startswith("# BEGIN rn-forge kiln")
