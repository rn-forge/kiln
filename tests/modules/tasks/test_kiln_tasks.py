"""`kiln:apply` runs the kiln the repository pins; kiln's own runs its tree."""

from __future__ import annotations
from pathlib import Path
from rn_forge.kiln.archetypes import KILN_GIT
from rn_forge.kiln.modules.core import cycle
from tests.conftest import write_config
from tests.modules.tasks.support import _load, _root


def test_kiln_apply_task_runs_the_pinned_kiln(tmp_path: Path) -> None:
    root = _root(tmp_path, "python-tool")
    cycle.apply(root, home=tmp_path / "home")
    cmds = _load(root, "tasks/kiln.yml")["tasks"]["apply"]["cmds"]
    assert cmds == [
        f'uvx --from "rn-forge-kiln @ {KILN_GIT}@$({{{{.KILN}}}} upgrade --show)"'
        " kiln apply {{.CLI_ARGS}}"
    ]


def test_kiln_own_apply_task_runs_its_working_tree(tmp_path: Path) -> None:
    root = write_config(
        tmp_path,
        "python-tool",
        name="kiln",
        docs="mkdocs",
        tail='\n[archetype."python-tool"]\nmodule = "rn_forge.kiln"\n',
    )
    cycle.apply(root, home=tmp_path / "home")
    cmds = _load(root, "tasks/kiln.yml")["tasks"]["apply"]["cmds"]
    assert cmds == ["{{.KILN}} apply {{.CLI_ARGS}}"]
