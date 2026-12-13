"""Tests for rn_forge.kiln.modules.docs.layout."""

from __future__ import annotations

import pytest

from rn_forge.kiln.modules.docs import layout


@pytest.mark.parametrize(
    ("number", "expected"),
    [(1, "E1-E10"), (10, "E1-E10"), (11, "E11-E20"), (28, "E21-E30")],
)
def test_range_dir_names_the_ten_epic_range(number: int, expected: str) -> None:
    assert layout.range_dir(number) == expected


def test_the_patterns_match_kiln_names() -> None:
    assert layout.EPIC_DIR.match("E28-release-1-reset")
    assert not layout.EPIC_DIR.match("E21-E30")
    assert layout.RANGE_DIR.match("E21-E30")
    assert layout.FEATURE_PAGE.match("F28.3-constants-and-utilities.md")
    assert not layout.FEATURE_PAGE.match("F28.3-Bad.md")
