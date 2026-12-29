"""What the seeded development guide says about a vulnerable npm package."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.docs import DOCS
from tests.conftest import write_config

DEV = "docs/guides/development.md"


def _guide(tmp_path: Path, archetype: str, **kwargs: Any) -> str:
    root = write_config(tmp_path / archetype, archetype, name="demo", **kwargs)
    artifacts = {a.key: a for a in DOCS.artifacts(load_config(root), root)}
    return artifacts[DEV].content


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.NODE_LIB, ArchetypeName.PYTHON_WEB_APP]
)
def test_the_development_guide_says_how_to_accept_an_npm_vulnerability(
    tmp_path: Path, archetype: str
) -> None:
    kwargs: dict[str, Any] = {}
    if archetype == ArchetypeName.PYTHON_WEB_APP:
        kwargs.update(backend="fastapi", frontend="angular")
    assert "ignoreGhsas" in _guide(tmp_path, archetype, **kwargs)
    assert "ignoreGhsas" not in _guide(tmp_path, ArchetypeName.PYTHON_TOOL)
