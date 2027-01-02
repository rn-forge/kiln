"""How the releasing runbook takes in a dependency update."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.constants import ArchetypeName
from tests.modules.docs.test_artifacts import RELEASING, _release_pages


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB, ArchetypeName.NODE_LIB],
)
def test_releasing_takes_each_dependabot_update_as_one_commit(
    tmp_path: Path, archetype: str
) -> None:
    release = "pypi" if archetype == ArchetypeName.PYTHON_LIB else None
    page = _release_pages(tmp_path, archetype, release=release)[RELEASING]
    section = page[
        page.index("## Dependabot updates") : page.index("## Cutting a release")
    ]
    position = 0
    for command in (
        "git merge --squash dependabot-<number>",
        "task setup",
        "task validate",
        'git commit -a -m "Absorb Dependabot #<number>"',
    ):
        position = section.index(command, position) + len(command)
    for command in ("git add -A", "git stash -u", "git reset --merge"):
        assert command in section
    assert "--no-ff" not in section
    assert "git merge --abort" not in section
