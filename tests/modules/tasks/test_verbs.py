"""The root verbs the Taskfile renders and the tools its header forbids."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.tasks.artifacts import _context, render  # pyright: ignore[reportPrivateUsage]
from rn_forge.kiln.modules.tasks.config import root_verbs
from rn_forge.kiln.modules.tasks.verbs import root_tasks
from tests.conftest import LIB_PACKAGES, write_config
from rn_forge.kiln.constants import ArchetypeName

CELLS: list[tuple[str, dict[str, object]]] = [
    (ArchetypeName.PYTHON_APP, {}),
    (ArchetypeName.PYTHON_TOOL, {}),
    (ArchetypeName.PYTHON_LIB, {"packages": LIB_PACKAGES}),
    (ArchetypeName.PYTHON_WEB_API, {"backend": "fastapi"}),
    (ArchetypeName.PYTHON_WEB_APP, {"backend": "fastapi", "frontend": "angular"}),
    (ArchetypeName.NODE_LIB, {}),
    (ArchetypeName.DOCS_SITE, {"sonar": False}),
]


@pytest.mark.parametrize(("archetype", "extra"), CELLS, ids=[c[0] for c in CELLS])
def test_root_tasks_name_exactly_the_root_verbs(
    tmp_path: Path, archetype: str, extra: dict[str, object]
) -> None:
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    config = KilnConfig.load(tmp_path)
    manifest = config.manifest
    node = bool(manifest.frontend) or manifest.layout == "node"
    context = _context(config, node=node)
    assert tuple(task.name for task in root_tasks(context)) == root_verbs(config)


@pytest.mark.parametrize(
    ("archetype", "extra"),
    [
        c
        for c in CELLS
        if c[0]
        in (
            ArchetypeName.PYTHON_APP,
            ArchetypeName.PYTHON_WEB_APP,
            ArchetypeName.NODE_LIB,
            ArchetypeName.DOCS_SITE,
        )
    ],
)
def test_header_lists_the_forbidden_tools(
    tmp_path: Path, archetype: str, extra: dict[str, object]
) -> None:
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    config = KilnConfig.load(tmp_path)
    taskfile = next(a for a in render(config) if a.path == "Taskfile.yml")
    header = taskfile.content.split("\n# This file holds wrappers only", 1)[0]
    text = " ".join(re.sub(r"^# ?", "", line) for line in header.splitlines()[3:])
    text = " ".join(text.split())
    position = 0
    for tool in config.manifest.forbidden_tools:
        found = text.find(f"`{tool}`", position)
        assert found >= position, tool
        position = found
