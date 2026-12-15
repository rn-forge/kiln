"""What an applied config leaves in `state.json`.

The `repo` fixture is a copy of the rendered `python-tool` repo
`tests/commands/test_apply.py` builds on.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.modules.core import cycle
from rn_forge.kiln.constants import ArchetypeName

CONFIG_PATH = Path(".rn-forge") / "kiln" / "config.toml"
STATE_PATH = Path(".rn-forge") / "kiln" / "state.json"


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def _set_owner(root: Path, owner: str) -> None:
    config_path = root / CONFIG_PATH
    text = config_path.read_text(encoding="utf-8")
    assert 'owner = "rn-forge"' in text
    config_path.write_text(
        text.replace('owner = "rn-forge"', f'owner = "{owner}"'), encoding="utf-8"
    )


def test_a_second_apply_leaves_the_state_unchanged(repo: Path) -> None:
    _set_owner(repo, "rn-apps")
    cycle.apply(repo)
    before = (repo / STATE_PATH).read_bytes()

    cycle.apply(repo)

    assert (repo / STATE_PATH).read_bytes() == before


def test_apply_drops_recorded_provenance(repo: Path) -> None:
    state_path = repo / STATE_PATH
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["metadata"]["config_provenance"] = {
        "repository.owner": {"layer": "flags", "value": "rn-forge"}
    }
    state_path.write_text(json.dumps(state), encoding="utf-8")

    cycle.apply(repo)

    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert "config_provenance" not in state["metadata"]
