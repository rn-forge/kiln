"""The `AGENTS.md` entrypoint bullet names the manifest's tools and the root verbs."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from tests.conftest import LIB_PACKAGES, write_config

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig, root_verbs
from rn_forge.kiln.modules.instructions.artifacts import render
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.modules.tasks import TASKS

CASES = list(archetypes.shipped())

COUNT_WORDS = {7: "seven", 12: "twelve"}


def _bullet(root: Path, archetype: str) -> tuple[KilnConfig, str]:
    write_config(
        root,
        archetype,
        release="none" if archetype == ArchetypeName.DOCS_SITE else None,
        sonar=archetype != ArchetypeName.DOCS_SITE,
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
        backend="fastapi" if archetype.startswith("python-web") else None,
        frontend="angular" if archetype == ArchetypeName.PYTHON_WEB_APP else None,
    )
    config = load_config(root)
    block = next(
        a for a in render(config, TASKS.public_tasks) if a.path == "AGENTS.md"
    ).content
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if "**Entrypoint:**" in line)
    end = start + 1
    while end < len(lines) and lines[end].startswith("  "):
        end += 1
    return config, " ".join(line.strip() for line in lines[start:end])


@pytest.mark.parametrize("archetype", CASES)
def test_the_bullet_names_the_manifests_tools(tmp_path: Path, archetype: str) -> None:
    config, bullet = _bullet(tmp_path, archetype)
    clause = bullet.split(" — the ")[0]
    named = set(re.findall(r"`([^`]+)`", clause)) - {"task"}
    assert named == set(archetypes.load(archetype).forbidden_tools)
    assert config.manifest.forbidden_tools == archetypes.load(archetype).forbidden_tools


@pytest.mark.parametrize("archetype", CASES)
def test_the_bullet_names_the_root_verbs(tmp_path: Path, archetype: str) -> None:
    config, bullet = _bullet(tmp_path, archetype)
    verbs = [verb for verb in root_verbs(config) if verb != "dev"]
    match = re.search(r"the (\w+) root verbs are `([^`]+)`", bullet)
    assert match is not None
    assert match.group(1) == COUNT_WORDS[len(verbs)]
    assert set(match.group(2).split()) == set(verbs)
