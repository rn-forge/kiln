from __future__ import annotations

from rn_forge.kiln.utils.ranges import Move, changelog_between

CHANGELOG = """# Changelog

## [Unreleased]

- pending

## [0.10.0] - 2026-12-10

- ten

## 0.9.1 (2026-12-01)

- nine one

## [0.9.0]

- nine
"""


def test_changelog_between_reads_bracketed_and_bare_headings() -> None:
    result = changelog_between(CHANGELOG, "0.9.0", "0.10.0")
    assert result == (
        "## [0.10.0] - 2026-12-10\n\n- ten\n\n## 0.9.1 (2026-12-01)\n\n- nine one"
    )


def test_changelog_between_without_a_floor_keeps_everything_up_to_new() -> None:
    result = changelog_between(CHANGELOG, None, "0.9.1")
    assert "## [0.9.0]" in result
    assert "## 0.9.1" in result
    assert "0.10.0" not in result
    assert "Unreleased" not in result


def test_move_names_its_dependency() -> None:
    assert Move("p", "n", None, "^1", None, False).name == "n"
