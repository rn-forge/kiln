"""How an applied config records which layer each key came from.

The `repo` fixture is a copy of the rendered `python-tool` repo
`tests/commands/test_apply.py` builds on. Its recorded provenance is replaced
with what a flags-only `kiln new` leaves: every committed key attributed to the
flags layer.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.modules.core import cycle
from rn_forge.kiln.modules.core.config.manager import FLAGS_LAYER

CONFIG_PATH = Path(".rn-forge") / "kiln" / "config.toml"
STATE_PATH = Path(".rn-forge") / "kiln" / "state.json"


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    root = rendered_copy("python-tool")
    cycle.apply(root)
    _seed_flags_provenance(root)
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def _seed_flags_provenance(root: Path) -> None:
    """Record every committed key as flags-layer provenance, as `kiln new` would."""
    document = tomllib.loads((root / CONFIG_PATH).read_text(encoding="utf-8"))
    provenance = {
        path: {"layer": FLAGS_LAYER, "value": value}
        for path, value in DictUtils.flatten(document).items()
    }
    state_path = root / STATE_PATH
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state.setdefault("metadata", {})["config_provenance"] = provenance
    state_path.write_text(json.dumps(state), encoding="utf-8")


def _set_owner(root: Path, owner: str) -> None:
    config_path = root / CONFIG_PATH
    text = config_path.read_text(encoding="utf-8")
    assert 'owner = "rn-forge"' in text
    config_path.write_text(
        text.replace('owner = "rn-forge"', f'owner = "{owner}"'), encoding="utf-8"
    )


def _recorded_provenance(root: Path) -> dict[str, Any]:
    state = json.loads((root / STATE_PATH).read_text(encoding="utf-8"))
    return state["metadata"]["config_provenance"]


def test_apply_records_an_edited_key_under_the_repo_layer(repo: Path) -> None:
    _set_owner(repo, "rn-apps")

    cycle.apply(repo)

    entry = _recorded_provenance(repo)["repository.owner"]
    assert entry == {"layer": "repo", "value": "rn-apps"}


def test_a_second_apply_leaves_the_state_unchanged(repo: Path) -> None:
    _set_owner(repo, "rn-apps")
    cycle.apply(repo)
    before = (repo / STATE_PATH).read_bytes()

    cycle.apply(repo)

    assert (repo / STATE_PATH).read_bytes() == before


def test_an_unedited_key_keeps_its_layer(repo: Path) -> None:
    seeded = _recorded_provenance(repo)["repository.name"]
    _set_owner(repo, "rn-apps")

    cycle.apply(repo)

    assert _recorded_provenance(repo)["repository.name"] == seeded
    assert seeded["layer"] == FLAGS_LAYER


def test_a_repo_key_removed_from_the_config_leaves_the_provenance(repo: Path) -> None:
    state_path = repo / STATE_PATH
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["metadata"]["config_provenance"]["archetype.gone"] = {
        "layer": "repo",
        "value": "removed",
    }
    state["metadata"]["config_provenance"]["tasks.omitted"] = {
        "layer": "defaults",
        "value": [],
    }
    state_path.write_text(json.dumps(state), encoding="utf-8")

    cycle.apply(repo)

    recorded = _recorded_provenance(repo)
    assert "archetype.gone" not in recorded
    assert recorded["tasks.omitted"] == {"layer": "defaults", "value": []}
