"""`task deps:upgrade` is in every archetype, under a namespace kiln owns."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.tasks import TASKS
from tests.conftest import write_config
from tests.modules.tasks.support import (
    RENDER_CELLS,
    _load,
    _root,
    _web_root,
)


@pytest.mark.parametrize(
    ("archetype", "extra"), [*RENDER_CELLS, (ArchetypeName.DOCS_SITE, "")]
)
def test_every_archetype_has_the_upgrade_command(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    if archetype.startswith("python-web"):
        root = _web_root(tmp_path, archetype, "fastapi", extra=extra)
    elif archetype == ArchetypeName.DOCS_SITE:
        root = write_config(tmp_path, archetype, sonar=False, release="none")
    else:
        root = _root(tmp_path, archetype)
    config = load_config(root)
    public = {task.name: task.desc for task in TASKS.public_tasks(config)}
    assert public.get("deps:upgrade")
    rendered = {a.path: a.content for a in TASKS.artifacts(config, root)}
    assert "upgrade-package {{.CLI_ARGS}}" in str(rendered["tasks/deps.yml"])


def test_an_include_cannot_take_the_deps_namespace(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        extra='\n[tasks]\nincludes = [{ namespace = "deps", taskfile = "tasks/x.yml" }]\n',
    )
    with pytest.raises(AppException, match="deps"):
        load_config(root)
