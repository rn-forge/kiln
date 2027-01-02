"""The frontends table has a row for every frontend the settings accept."""

from __future__ import annotations

from typing import get_args

from rn_forge.kiln.modules.node.config import WebPart
from rn_forge.kiln.modules.node.frontends import FRONTENDS


def test_every_frontend_value_has_a_row() -> None:
    assert set(FRONTENDS) == set(get_args(WebPart.model_fields["frontend"].annotation))


def test_only_angular_scaffolds_and_seeds() -> None:
    assert FRONTENDS["angular"].scaffold
    assert FRONTENDS["angular"].starter
    for name in ("react", "svelte"):
        assert not FRONTENDS[name].scaffold
        assert not FRONTENDS[name].starter
