"""Tests for rn_forge.kiln.modules.docs.layout."""

from __future__ import annotations

import pytest

from rn_forge.kiln.modules.docs import layout, policy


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


def test_release_range_dir() -> None:
    assert policy.release_range_dir(1) == "R1-R10"
    assert policy.release_range_dir(10) == "R1-R10"
    assert policy.release_range_dir(11) == "R11-R20"
    assert policy.release_range_dir(19) == "R11-R20"
    with pytest.raises(ValueError):
        policy.release_range_dir(0)
