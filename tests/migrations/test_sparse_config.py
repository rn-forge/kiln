"""Tests for rn_forge.kiln.migrations.sparse_config."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import write_config

from rn_forge.kiln import commands, migrations
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import CONFIG_PATH, STATE_PATH
from rn_forge.kiln.modules.core.config import catalog

FIXTURES = Path(__file__).parent.parent / "fixtures" / "migrations" / "sparse_config"
KEY = "docs.site_dir"
VALUE = ".docs-site"


def _repo(tmp_path: Path, layer: str | None = "defaults", value: Any = VALUE) -> Path:
    root = tmp_path / "repo"
    write_config(root, docs="mkdocs", docs_extra=f'site_dir = "{VALUE}"')
    if layer is not None:
        _record(root, {KEY: {"layer": layer, "value": value}})
    return root


def _record(root: Path, provenance: dict[str, Any]) -> None:
    state = root / STATE_PATH
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(
        json.dumps({"metadata": {"config_provenance": provenance}}), encoding="utf-8"
    )


def _tree(root: Path) -> dict[Path, bytes]:
    return {
        path: path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and "backups" not in path.parts
    }


def _run(root: Path, tmp_path: Path) -> migrations.Migrated:
    return migrations.run(root, KilnConfig.load(root), home=tmp_path / "home")


def test_an_unchanged_default_is_commented(tmp_path: Path) -> None:
    migration = _run(_repo(tmp_path), tmp_path)
    assert migration.commented == (KEY,)
    assert migration.config is not None
    assert KEY not in catalog.set_paths(migration.config.document)


@pytest.mark.parametrize("layer", ["flags", "repo"])
def test_flags_and_repo_keys_stay_active(tmp_path: Path, layer: str) -> None:
    migration = _run(_repo(tmp_path, layer), tmp_path)
    assert migration.commented == ()
    assert migration.config is None


def test_a_changed_default_value_stays_active(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    config = root / CONFIG_PATH
    config.write_text(
        config.read_text(encoding="utf-8").replace(VALUE, "other"), encoding="utf-8"
    )
    migration = _run(root, tmp_path)
    assert migration.commented == ()
    assert migration.config is None


def test_a_stale_default_stays_active(tmp_path: Path) -> None:
    migration = _run(_repo(tmp_path, value="old-default"), tmp_path)
    assert migration.commented == ()
    assert migration.config is None


def test_no_recorded_provenance_keeps_every_key(tmp_path: Path) -> None:
    root = _repo(tmp_path, layer=None)
    assert _run(root, tmp_path).config is None
    (root / STATE_PATH).write_text('{"metadata": {}}', encoding="utf-8")
    assert _run(root, tmp_path).config is None


def test_apply_writes_the_commented_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    monkeypatch.chdir(root)
    commands.apply(force_all=True)
    text = (root / CONFIG_PATH).read_text(encoding="utf-8")
    assert f'# site_dir = "{VALUE}"' in text
    assert "\nsite_dir" not in text
    state = json.loads((root / STATE_PATH).read_text(encoding="utf-8"))
    assert "config_provenance" not in state["metadata"]
    before = _tree(root)
    commands.apply(force_all=True)
    assert _tree(root) == before


COMMENTED: dict[str, list[str]] = {
    "pykit": [
        "ci.doctor_full",
        "ci.hooks.docs",
        "ci.hooks.setup",
        "ci.provider",
        "ci.sonar",
        "ci.sonar_coverage_exclusions",
        "ci.sonar_exclusions",
        "docs.external_url",
        "docs.site_dir",
        "repository.lifecycle",
    ],
    "apollo": [
        "archetype.api_dir",
        "archetype.web_dir",
        "ci.doctor_full",
        "ci.hooks.docs",
        "ci.provider",
        "ci.sonar",
        "ci.sonar_coverage_exclusions",
        "ci.sonar_exclusions",
        "docs.external_url",
        "docs.site_dir",
        "repository.lifecycle",
    ],
    "agentkit": [
        "ci.doctor_full",
        "ci.hooks.docs",
        "ci.hooks.setup",
        "ci.provider",
        "ci.sonar",
        "ci.sonar_coverage_exclusions",
        "ci.sonar_exclusions",
        "docs.external_url",
        "docs.site_dir",
    ],
}


@pytest.mark.parametrize("repo", ["pykit", "apollo", "agentkit"])
def test_the_adopter_configs_become_sparse(tmp_path: Path, repo: str) -> None:
    root = tmp_path / repo
    (root / CONFIG_PATH.parent).mkdir(parents=True)
    shutil.copy(FIXTURES / repo / "config.toml", root / CONFIG_PATH)
    shutil.copy(FIXTURES / repo / "state.json", root / STATE_PATH)
    migration = migrations.run(root, KilnConfig.load(root), home=tmp_path / "home")
    assert list(migration.commented) == COMMENTED[repo]
    assert migration.config is not None
    kept = catalog.set_paths(migration.config.document)
    recorded = json.loads((root / STATE_PATH).read_text(encoding="utf-8"))["metadata"][
        "config_provenance"
    ]
    old = f"archetype.{migration.config.archetype}."
    for path, entry in recorded.items():
        if entry["layer"] in ("flags", "repo"):
            parts = path.replace(old, "archetype.", 1).split(".")
            assert any(".".join(parts[:i]) in kept for i in range(1, len(parts) + 1))
