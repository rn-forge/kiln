"""The `AGENTS.md` entrypoint bullet names the manifest's tools and the root verbs."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from tests.conftest import LIB_PACKAGES, write_config

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig, root_verbs
from rn_forge.kiln.modules.instructions.artifacts import render

CASES = [
    (name, docs)
    for name in (
        "python-app",
        "python-tool",
        "python-lib",
        "python-web-api",
        "python-web-app",
        "node-lib",
    )
    for docs in ("none", "mkdocs")
] + [("docs-site", "mkdocs")]

COUNT_WORDS = {6: "six", 10: "ten"}


def _bullet(root: Path, archetype: str, docs: str) -> tuple[KilnConfig, str]:
    write_config(
        root,
        archetype,
        docs=docs,
        release="none" if archetype == "docs-site" else None,
        sonar=archetype != "docs-site",
        packages=LIB_PACKAGES if archetype == "python-lib" else None,
        backend="fastapi" if archetype.startswith("python-web") else None,
        frontend="angular" if archetype == "python-web-app" else None,
    )
    config = KilnConfig.load(root)
    block = next(a for a in render(config) if a.path == "AGENTS.md").content
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if "**Entrypoint:**" in line)
    end = start + 1
    while end < len(lines) and lines[end].startswith("  "):
        end += 1
    return config, " ".join(line.strip() for line in lines[start:end])


@pytest.mark.parametrize(("archetype", "docs"), CASES)
def test_the_bullet_names_the_manifests_tools(
    tmp_path: Path, archetype: str, docs: str
) -> None:
    config, bullet = _bullet(tmp_path, archetype, docs)
    clause = bullet.split(" — the ")[0]
    named = set(re.findall(r"`([^`]+)`", clause)) - {"task"}
    assert named == set(archetypes.load(archetype).forbidden_tools)
    assert config.manifest.forbidden_tools == archetypes.load(archetype).forbidden_tools


@pytest.mark.parametrize(("archetype", "docs"), CASES)
def test_the_bullet_names_the_root_verbs(
    tmp_path: Path, archetype: str, docs: str
) -> None:
    config, bullet = _bullet(tmp_path, archetype, docs)
    verbs = [verb for verb in root_verbs(config) if verb != "dev"]
    match = re.search(r"the (\w+) root verbs are `([^`]+)`", bullet)
    assert match is not None
    assert match.group(1) == COUNT_WORDS[len(verbs)]
    assert set(match.group(2).split()) == set(verbs)
