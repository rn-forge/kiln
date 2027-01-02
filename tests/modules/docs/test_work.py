"""Tests for rn_forge.kiln.modules.docs.work."""

from __future__ import annotations

from pathlib import Path

import mdformat
import pytest

from rn_forge.kiln.modules.docs.layout import EPIC_RANGE, epic_range, range_label
from rn_forge.kiln.modules.docs.work.model import (
    BOARD_BLOCK,
    EPICS_BLOCK,
    FEATURES_BLOCK,
    SCOPE_BLOCK,
    STORIES_BLOCK,
    STORY_HEADING_RE,
    Story,
    Work,
    load_work,
    read_stories,
)
from rn_forge.kiln.modules.docs.work.render import (
    render_board,
    render_epics,
    render_features,
    render_scope,
    render_stories,
)
from rn_forge.kiln.modules.docs.work.validate import validate

TABLE = "|  |  |\n| -- | -- |\n"
EPIC = (
    "# E1 — Epic\n\n" + TABLE + "| **State** | Active |\n"
    "| **Start Date** | 2026-01-01 |\n"
)
EPIC_ROWS = (
    EPIC + "\n| ID | Feature | State | Tags |\n| -- | -- | -- | -- |\n"
    "| [F1.1](F1.1-a.md) | A | Active | |\n"
    "| [F1.2](F1.2-b.md) | B | New | deferred |\n"
)
ACTIVE = (
    "# F1.1 — A\n\n" + TABLE + "| **State** | Active |\n| **Parent** | E1 |\n"
    "| **Iteration** | [release-1](../../../../releases/R1-R10/release-1/index.md) |\n"
    "| **Start Date** | 2026-01-01 |\n"
    "| **Predecessors** | none |\n"
)
DEFERRED = (
    "# F1.2 — B\n\n" + TABLE + "| **State** | New |\n| **Parent** | E1 |\n"
    "| **Tags** | deferred |\n| **Predecessors** | none |\n"
    "| **Entry criteria** | later |\n"
)
RELEASE = "# Release 1\n\n" + TABLE + "| **Status** | in progress |\n"

VALID = {
    "specs/epics/E1-E10/E1-x/index.md": EPIC,
    "specs/epics/E1-E10/E1-x/F1.1-a.md": ACTIVE,
    "specs/epics/E1-E10/E1-x/F1.2-b.md": DEFERRED,
    "releases/R1-R10/release-1/index.md": RELEASE,
}


def codes(tmp_path: Path, files: dict[str, str]) -> list[str]:
    docs = tmp_path / "docs"
    for name, text in files.items():
        path = docs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return [f.code for f in validate(load_work(docs), tmp_path)]


def broken(tmp_path: Path, name: str, old: str, new: str) -> list[str]:
    return codes(tmp_path, {**VALID, name: VALID[name].replace(old, new)})


def _release_meta(tmp_path: Path, text: str) -> tuple[tuple[str, str], ...]:
    page = tmp_path / "docs/releases/R1-R10/release-1/index.md"
    page.parent.mkdir(parents=True)
    page.write_text(text, encoding="utf-8")
    return load_work(tmp_path / "docs").releases[0].page.meta


def test_read_metadata_accepts_both_table_styles(tmp_path: Path) -> None:
    plain = "# T\n\n| | |\n| --- | --- |\n| **State** | New |\n| **Tags** | a, b |\n"
    mdformat = "# T\n\n|  |  |\n| -- | -- |\n| **State** | New |\n| **Tags** | a, b |\n"
    expected = (("State", "New"), ("Tags", "a, b"))
    assert _release_meta(tmp_path / "plain", plain) == expected
    assert _release_meta(tmp_path / "mdformat", mdformat) == expected


def test_read_metadata_after_an_introduction(tmp_path: Path) -> None:
    text = "# T\n\nfirst\n\nsecond\n\n" + TABLE + "| **State** | New |\n"
    assert _release_meta(tmp_path, text) == (("State", "New"),)


def test_read_metadata_none_when_the_table_is_in_a_later_section(
    tmp_path: Path,
) -> None:
    text = "# T\n\ntext\n\n## Later\n\n" + TABLE + "| **State** | New |\n"
    assert _release_meta(tmp_path, text) == ()


def test_valid_tree_has_no_findings(tmp_path: Path) -> None:
    assert codes(tmp_path, VALID) == []


E = "specs/epics/E1-E10/E1-x/index.md"
F1 = "specs/epics/E1-E10/E1-x/F1.1-a.md"
F2 = "specs/epics/E1-E10/E1-x/F1.2-b.md"
R = "releases/R1-R10/release-1/index.md"


@pytest.mark.parametrize(
    ("code", "name", "old", "new"),
    [
        ("no-metadata", F1, TABLE, "text\n\n## Later\n\n" + TABLE),
        (
            "unknown-key",
            F1,
            "| **Parent** | E1 |",
            "| **Parent** | E1 |\n| **Bogus** | x |",
        ),
        (
            "repeated-key",
            F1,
            "| **Parent** | E1 |",
            "| **Parent** | E1 |\n| **Parent** | E1 |",
        ),
        (
            "key-order",
            F1,
            "| **State** | Active |\n| **Parent** | E1 |",
            "| **Parent** | E1 |\n| **State** | Active |",
        ),
        ("missing-key", F1, "| **Parent** | E1 |\n", ""),
        ("invalid-state", E, "| **State** | Active |", "| **State** | Done |"),
        ("dates", E, "| **Start Date** | 2026-01-01 |\n", ""),
        ("dates", F1, "| **Start Date** | 2026-01-01 |\n", ""),
        (
            "dates",
            F2,
            "| **Tags** | deferred |",
            "| **Tags** | deferred |\n| **Start Date** | 2026-01-01 |",
        ),
        (
            "dates",
            R,
            "in progress |",
            "in progress |\n| **Finish Date** | 2026-02-02 |",
        ),
        ("entry-criteria", F2, "| **Tags** | deferred |\n", ""),
        (
            "iteration",
            F1,
            "| **Iteration** | [release-1](../../../../releases/R1-R10/release-1/index.md) |\n",
            "",
        ),
        ("iteration", F1, "release-1](", "release-9]("),
    ],
)
def test_each_rule_reports_one_finding(
    tmp_path: Path, code: str, name: str, old: str, new: str
) -> None:
    assert old in VALID[name]
    assert broken(tmp_path, name, old, new) == [f"docs.work-{code}"]


@pytest.mark.parametrize(
    ("state", "closed"),
    [("Closed", "| **Closed Date** | 2026-01-02 |\n"), ("Removed", "")],
)
def test_a_finished_feature_may_lack_its_start_date(
    tmp_path: Path, state: str, closed: str
) -> None:
    feature = ACTIVE.replace("| Active |", f"| {state} |").replace(
        "| **Start Date** | 2026-01-01 |\n", closed
    )
    assert "docs.work-dates" not in codes(tmp_path, {**VALID, F1: feature})


def test_an_introduction_changes_nothing_derived(tmp_path: Path) -> None:
    introduced = {
        name: text.replace("\n\n", "\n\nAn introduction.\n\n", 1)
        for name, text in VALID.items()
    }
    plain = _tree(tmp_path / "plain", VALID)
    work = _tree(tmp_path / "introduced", introduced)

    def rendered(tree: Work) -> list[str]:
        return [
            render_board(tree),
            render_epics(tree),
            *(render_features(tree, epic) for epic in tree.epics),
            *(render_stories(feature) for feature in tree.features),
            *(render_scope(tree, release) for release in tree.releases),
        ]

    assert validate(work, tmp_path / "introduced") == []
    assert rendered(work) == rendered(plain)


def test_duplicate_ids(tmp_path: Path) -> None:
    files = {**VALID, "specs/epics/E1-E10/E1-x/F1.1-dup.md": ACTIVE}
    assert codes(tmp_path, files) == ["docs.work-duplicate-id"]


def test_reports_every_broken_page(tmp_path: Path) -> None:
    files = {
        **VALID,
        E: EPIC.replace("| **State** | Active |", "| **State** | Done |"),
        R: RELEASE.replace("in progress", "later"),
    }
    assert sorted(codes(tmp_path, files)) == ["docs.work-invalid-state"] * 2


def test_bare_id_row_is_never_compared(tmp_path: Path) -> None:
    rows = EPIC_ROWS.replace("[F1.1](F1.1-a.md)", "F1.1")
    assert codes(tmp_path, {**VALID, E: rows}) == ["docs.work-feature-table"] * 2


def _tree(tmp_path: Path, files: dict[str, str]):
    docs = tmp_path / "docs"
    for name, text in files.items():
        path = docs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return load_work(docs)


def _range(number: int) -> str:
    low = (number - 1) // 10 * 10 + 1
    return f"E{low}-E{low + 9}"


def _stable(block, body: str) -> None:
    fenced = f"{block.begin}\n{body}{block.end}\n"
    assert (
        mdformat.text(
            fenced,
            options={"wrap": 80, "compact_tables": True},
            extensions={"gfm", "tables", "mkdocs"},
        )
        == fenced
    )


RELEASE_2 = "# Release 2\n\n" + TABLE + "| **Status** | planned |\n"


def test_render_board_lists_releases_newest_first_and_the_backlog(
    tmp_path: Path,
) -> None:
    work = _tree(tmp_path, {**VALID, "releases/R1-R10/release-2/index.md": RELEASE_2})
    board = render_board(work)
    assert board == (
        "\n## Releases\n\n"
        "| Release | Status | Features |\n| -- | -- | -- |\n"
        "| [Release 2](../releases/R1-R10/release-2/index.md) | planned | — |\n"
        "| [Release 1](../releases/R1-R10/release-1/index.md) | in progress | 1 Active |\n"
        "\n## Backlog\n\nFeatures with no Iteration, by State and epic.\n"
        "\n### Deferred\n\n"
        "| Epic | Features | Entry criteria |\n| -- | -- | -- |\n"
        "| [E1 — Epic](epics/E1-E10/E1-x/index.md) | [F1.2](epics/E1-E10/E1-x/F1.2-b.md) "
        "| Per feature; see the epic. |\n\n"
    )
    _stable(BOARD_BLOCK, board)


def test_render_board_of_an_empty_tree(tmp_path: Path) -> None:
    board = render_board(_tree(tmp_path, {}))
    assert board == (
        "\n## Releases\n\n| Release | Status | Features |\n| -- | -- | -- |\n"
        "\n## Backlog\n\nEvery feature is on a release or Removed.\n\n"
    )
    _stable(BOARD_BLOCK, board)


def test_render_board_new_rows_and_fileless_and_empty_epics(
    tmp_path: Path,
) -> None:
    epic2 = "# E2 — Two\n\n" + TABLE + "| **State** | New |\n"
    epic3 = (
        "# E3 — Three\n\n" + TABLE + "| **State** | Closed |\n"
        "| **Start Date** | 2026-01-01 |\n| **Closed Date** | 2026-02-01 |\n\n"
        "| ID | Feature | State | Tags |\n| -- | -- | -- | -- |\n"
        "| F3.1 | Old | New | |\n| F3.2 | Gone | Removed | |\n"
        "| F3.3 | Later | New | deferred |\n"
    )
    work = _tree(
        tmp_path,
        {
            **VALID,
            "specs/epics/E1-E10/E2-y/index.md": epic2,
            "specs/epics/E1-E10/E3-z/index.md": epic3,
        },
    )
    board = render_board(work)
    assert (
        "### New\n\n| Epic | Features |\n| -- | -- |\n"
        "| [E2 — Two](epics/E1-E10/E2-y/index.md) | — |\n"
        "| [E3 — Three](epics/E1-E10/E3-z/index.md) | F3.1 |\n"
    ) in board
    assert (
        "| [E3 — Three](epics/E1-E10/E3-z/index.md) | F3.3 | Per feature; see the epic. |"
        in board
    )
    assert "F3.2" not in board
    _stable(BOARD_BLOCK, board)


def test_a_bare_row_with_a_file_is_listed_once(tmp_path: Path) -> None:
    epic = EPIC_ROWS.replace("[F1.2](F1.2-b.md)", "F1.2")
    board = render_board(
        _tree(tmp_path, {**VALID, "specs/epics/E1-E10/E1-x/index.md": epic})
    )
    assert (
        "| [E1 — Epic](epics/E1-E10/E1-x/index.md) | [F1.2](epics/E1-E10/E1-x/F1.2-b.md) "
        "| Per feature; see the epic. |\n"
    ) in board
    _stable(BOARD_BLOCK, board)


_ROWS_HEAD = "\n| ID | Feature | State | Tags |\n| -- | -- | -- | -- |\n"
_DEFERRED_E3 = (
    "# E3 — Three\n\n" + TABLE + "| **State** | New |\n| **Tags** | deferred |\n"
)
_E3 = "specs/epics/E1-E10/E3-z/index.md"
_E3_LINK = "[E3 — Three](epics/E1-E10/E3-z/index.md)"


def _feature_page(fid: str, state: str, extra: str = "") -> str:
    return f"# {fid} — T\n\n" + TABLE + f"| **State** | {state} |\n" + extra


def test_a_row_without_tags_takes_its_epics_tags(tmp_path: Path) -> None:
    epic = _DEFERRED_E3 + _ROWS_HEAD + "| F3.1 | Old | New | |\n"
    board = render_board(_tree(tmp_path, {_E3: epic}))
    assert (
        "### Deferred\n\n| Epic | Features | Entry criteria |\n| -- | -- | -- |\n"
        f"| {_E3_LINK} | F3.1 | Per feature; see the epic. |\n"
    ) in board
    assert "### New" not in board


def test_a_feature_file_does_not_take_its_epics_tags(tmp_path: Path) -> None:
    files = {
        _E3: _DEFERRED_E3,
        "specs/epics/E1-E10/E3-z/F3.1-a.md": _feature_page("F3.1", "New"),
    }
    board = render_board(_tree(tmp_path, files))
    assert (
        "### New\n\n| Epic | Features |\n| -- | -- |\n"
        f"| {_E3_LINK} | [F3.1](epics/E1-E10/E3-z/F3.1-a.md) |\n"
    ) in board
    assert "### Deferred" not in board


def test_a_removed_feature_is_not_in_the_backlog(tmp_path: Path) -> None:
    files = {
        "specs/epics/E1-E10/E1-x/index.md": EPIC,
        "specs/epics/E1-E10/E1-x/F1.1-a.md": _feature_page("F1.1", "Removed"),
        "specs/epics/E1-E10/E1-x/F1.2-b.md": _feature_page(
            "F1.2", "Removed", "| **Tags** | deferred |\n"
        ),
    }
    board = render_board(_tree(tmp_path, files))
    assert "Every feature is on a release or Removed." in board
    assert "F1.1" not in board
    assert "F1.2" not in board


def test_an_active_deferred_row_is_listed_as_deferred(tmp_path: Path) -> None:
    epic = EPIC + _ROWS_HEAD + "| F1.1 | A | Active | deferred |\n"
    board = render_board(_tree(tmp_path, {"specs/epics/E1-E10/E1-x/index.md": epic}))
    assert (
        "### Deferred\n\n| Epic | Features | Entry criteria |\n| -- | -- | -- |\n"
        "| [E1 — Epic](epics/E1-E10/E1-x/index.md) | F1.1 "
        "| Per feature; see the epic. |\n"
    ) in board
    assert "### New" not in board


def test_a_new_epic_with_no_features_is_listed_by_its_tags(tmp_path: Path) -> None:
    files = {
        "specs/epics/E1-E10/E2-y/index.md": (
            "# E2 — Two\n\n" + TABLE + "| **State** | New |\n"
        ),
        _E3: _DEFERRED_E3 + "| **Entry criteria** | when asked |\n",
    }
    board = render_board(_tree(tmp_path, files))
    assert (
        "### New\n\n| Epic | Features |\n| -- | -- |\n"
        "| [E2 — Two](epics/E1-E10/E2-y/index.md) | — |\n"
        "\n### Deferred\n\n| Epic | Features | Entry criteria |\n| -- | -- | -- |\n"
        f"| {_E3_LINK} | — | when asked |\n"
    ) in board


def test_backlog_features_are_in_number_order(tmp_path: Path) -> None:
    epic = EPIC + _ROWS_HEAD + "| F1.10 | C | New | |\n| F1.9 | B | New | |\n"
    files = {
        "specs/epics/E1-E10/E1-x/index.md": epic,
        "specs/epics/E1-E10/E1-x/F1.2-a.md": _feature_page("F1.2", "New"),
    }
    board = render_board(_tree(tmp_path, files))
    assert (
        "| [E1 — Epic](epics/E1-E10/E1-x/index.md) "
        "| [F1.2](epics/E1-E10/E1-x/F1.2-a.md), F1.9, F1.10 |\n"
    ) in board


def test_render_scope_orders_features_numerically(tmp_path: Path) -> None:
    def feature(fid: str, state: str) -> str:
        return (
            f"# {fid} — T\n\n" + TABLE + f"| **State** | {state} |\n"
            "| **Parent** | E1 |\n"
            "| **Iteration** | [Release 1](../../../../releases/R1-R10/release-1/index.md) |\n"
            "| **Predecessors** | none |\n"
        )

    work = _tree(
        tmp_path,
        {
            **VALID,
            "specs/epics/E1-E10/E1-x/F10.1-c.md": feature("F10.1", "New"),
            "specs/epics/E1-E10/E1-x/F2.1-d.md": feature("F2.1", "Closed"),
        },
    )
    scope = render_scope(work, work.releases[0])
    assert (
        scope
        == (
            "\n| Feature | Epic | State |\n| -- | -- | -- |\n"
            "| [F1.1 \u2014 A](../../../specs/epics/E1-E10/E1-x/F1.1-a.md) | E1 | Active |\n"
            "| [F2.1 \u2014 T](../../../specs/epics/E1-E10/E1-x/F2.1-d.md) | E1 | Closed |\n"
            "| [F10.1 \u2014 T](../../../specs/epics/E1-E10/E1-x/F10.1-c.md) | E1 | New |\n"
        )
        + "\n"
    )
    _stable(SCOPE_BLOCK, scope)


def test_render_scope_of_an_empty_release_keeps_the_header(
    tmp_path: Path,
) -> None:
    work = _tree(tmp_path, {**VALID, "releases/R1-R10/release-2/index.md": RELEASE_2})
    scope = render_scope(work, work.releases[1])
    assert scope == "\n| Feature | Epic | State |\n| -- | -- | -- |\n\n"
    _stable(SCOPE_BLOCK, scope)


def test_seeded_board_is_current() -> None:
    seed = (
        Path(__file__).parents[3]
        / "src/rn_forge/kiln/modules/docs/templates/docs/specs/index.md.j2"
    ).read_text(encoding="utf-8")
    body = seed.split(f"{BOARD_BLOCK.begin}\n", 1)[1].split(BOARD_BLOCK.end, 1)[0]
    assert body == render_board(Work((), (), ()))


def test_epic_range_groups_by_tens() -> None:
    assert EPIC_RANGE == 10
    assert [epic_range(n) for n in (1, 4, 10, 11, 13, 20, 21)] == [
        (1, 10),
        (1, 10),
        (1, 10),
        (11, 20),
        (11, 20),
        (11, 20),
        (21, 30),
    ]
    assert range_label(11, 20) == "E11\u2013E20"


def _epic(number: int, state: str, rest: str = "", title: str = "T") -> str:
    start = "| **Start Date** | 2026-01-01 |\n" if state == "Active" else ""
    return (
        f"# E{number} \u2014 {title}\n\n"
        + TABLE
        + f"| **State** | {state} |\n"
        + (start + rest)
    )


def test_render_epics_puts_each_range_under_its_own_heading(
    tmp_path: Path,
) -> None:
    work = _tree(
        tmp_path,
        {
            **VALID,
            "specs/epics/E11-E20/E12-z/index.md": _epic(12, "New", title="Twelve"),
        },
    )
    body = render_epics(work)
    by_number = body.index("## By number")
    assert body.index("### E1\u2013E10") > by_number
    assert body.index("### E1\u2013E10") < body.index("### E11\u2013E20")
    assert "(#e1e10)" not in body
    assert (
        "| [E12 \u2014 Twelve](E11-E20/E12-z/index.md) | New | \u2014 | \u2014 |"
        in body[by_number:]
    )
    _stable(EPICS_BLOCK, body)


def test_one_epic_gives_one_range_and_two_jump_links(tmp_path: Path) -> None:
    body = render_epics(_tree(tmp_path, VALID))
    assert body.count("### E") == 1
    assert body.count("](#") == 2
    assert (
        "Jump to:\n\n- [By status](#by-status)\n- [By number](#by-number)\n\n" in body
    )
    _stable(EPICS_BLOCK, body)


def test_the_jump_list_is_by_status_and_by_number_only(tmp_path: Path) -> None:
    work = _tree(
        tmp_path,
        {
            **VALID,
            **{
                f"specs/epics/{_range(n)}/E{n}-z/index.md": _epic(n, "New")
                for n in (12, 25, 31)
            },
        },
    )
    body = render_epics(work)
    assert body.startswith(
        "\nJump to:\n\n- [By status](#by-status)\n- [By number](#by-number)\n\n"
        "## By status\n"
    )
    for label in ("E1\u2013E10", "E11\u2013E20", "E21\u2013E30", "E31\u2013E40"):
        assert f"### {label}\n" in body
    _stable(EPICS_BLOCK, body)


def _status_tree(tmp_path: Path, states: dict[int, tuple[str, str]]):
    files = {
        f"specs/epics/{_range(n)}/E{n}-z/index.md": _epic(n, state, rest, title=f"E{n}")
        for n, (state, rest) in states.items()
    }
    return _tree(
        tmp_path, {k: v for k, v in VALID.items() if "epics/" not in k} | files
    )


def test_render_epics_lists_open_epics_by_status_before_by_number(
    tmp_path: Path,
) -> None:
    work = _status_tree(
        tmp_path,
        {
            1: ("Active", ""),
            2: ("New", ""),
            3: ("New", "| **Tags** | deferred |\n| **Entry criteria** | later |\n"),
            4: ("Removed", ""),
            5: ("Closed", ""),
            12: ("Closed", ""),
        },
    )
    body = render_epics(work)
    assert body.startswith(
        "\nJump to:\n\n- [By status](#by-status)\n- [By number](#by-number)\n\n"
        "## By status\n"
    )
    by_number = body.index("## By number")
    headings = [
        body.index(f"### {name}\n") for name in ("Active", "New", "Deferred", "Removed")
    ]
    assert headings == sorted(headings)
    assert all(h < by_number for h in headings)
    status = body[:by_number]
    for number in (1, 2, 3, 4):
        assert status.count(f"[E{number} \u2014 E{number}]") == 1
    assert "E5 " not in status
    assert "E12 " not in status
    for name, number in (("Active", 1), ("New", 2), ("Deferred", 3), ("Removed", 4)):
        start = body.index(f"### {name}\n")
        end = body.index("###", start + 3)
        assert body[start:end].count("\n| [E") == 1
        assert f"[E{number} " in body[start:end]
    numbered = body[by_number:]
    assert numbered.index("### E1\u2013E10") < numbered.index("### E11\u2013E20")
    assert "[E5 " in numbered
    assert "[E12 " in numbered.split("### E11\u2013E20")[1]
    _stable(EPICS_BLOCK, body)


def test_render_epics_says_every_epic_is_closed(tmp_path: Path) -> None:
    work = _status_tree(tmp_path, {1: ("Closed", ""), 2: ("Closed", "")})
    body = render_epics(work)
    start = body.index("## By status") + len("## By status")
    assert body[start : body.index("## By number")] == "\n\nEvery epic is Closed.\n\n"
    _stable(EPICS_BLOCK, body)


def test_render_epics_omits_a_status_with_no_epic(tmp_path: Path) -> None:
    work = _status_tree(tmp_path, {1: ("Active", ""), 2: ("Closed", "")})
    body = render_epics(work)
    assert "### Active\n" in body
    for name in ("New", "Deferred", "Removed"):
        assert f"### {name}\n" not in body
    _stable(EPICS_BLOCK, body)


def test_many_ranges_survive_mdformat_at_any_wrap(tmp_path: Path) -> None:
    work = _tree(
        tmp_path,
        {
            **VALID,
            **{
                f"specs/epics/{_range(n)}/E{n}-z/index.md": _epic(n, "New")
                for n in range(11, 100, 10)
            },
        },
    )
    body = render_epics(work)
    _stable(EPICS_BLOCK, body)
    fenced = f"{EPICS_BLOCK.begin}\n{body}{EPICS_BLOCK.end}\n"
    assert (
        mdformat.text(
            fenced,
            options={"wrap": "keep", "compact_tables": True},
            extensions={"gfm", "tables", "mkdocs"},
        )
        == fenced
    )


def test_features_count_files_or_rows_and_deferred_is_marked(
    tmp_path: Path,
) -> None:
    rows = (
        "\n| ID | Feature | State | Tags |\n| -- | -- | -- | -- |\n"
        "| F3.1 | A | Closed | |\n| F3.2 | B | New | |\n| F3.3 | C | New | |\n"
    )
    deferred = "| **Tags** | deferred |\n| **Entry criteria** | later |\n"
    work = _tree(
        tmp_path,
        {
            **VALID,
            "specs/epics/E1-E10/E3-y/index.md": _epic(3, "New", deferred + rows),
        },
    )
    body = render_epics(work)
    # The fixture epic's Active feature is in release-1 and its New one is not: the file states win.
    assert (
        "| [E1 \u2014 Epic](E1-E10/E1-x/index.md) | Active | 1 Active \u00b7 1 New | release-1 |"
        in body
    )
    assert (
        "| [E3 \u2014 T](E1-E10/E3-y/index.md) | New (deferred) | 2 New \u00b7 1 Closed | \u2014 |"
        in body
    )
    _stable(EPICS_BLOCK, body)


def test_iterations_are_distinct_and_sorted_by_release(tmp_path: Path) -> None:
    def feature(fid: str, release: int) -> str:
        return (
            f"# {fid} \u2014 T\n\n"
            + TABLE
            + "| **State** | New |\n| **Parent** | E1 |\n"
            f"| **Iteration** | [r](../../../../releases/release-{release}/index.md) |\n"
            "| **Predecessors** | none |\n"
        )

    work = _tree(
        tmp_path,
        {
            **VALID,
            "releases/R1-R10/release-2/index.md": RELEASE_2,
            "releases/R1-R10/release-10/index.md": RELEASE_2,
            "specs/epics/E1-E10/E1-x/F1.3-c.md": feature("F1.3", 10),
            "specs/epics/E1-E10/E1-x/F1.4-d.md": feature("F1.4", 2),
        },
    )
    assert "| release-1, release-2, release-10 |" in render_epics(work)


def test_no_epics_says_so() -> None:
    assert render_epics(Work((), (), ())) == "\nNo epics yet.\n\n"
    _stable(EPICS_BLOCK, render_epics(Work((), (), ())))


def test_seeded_epic_list_is_current() -> None:
    seed = (
        Path(__file__).parents[3]
        / "src/rn_forge/kiln/modules/docs/templates/docs/specs/epics/index.md.j2"
    ).read_text(encoding="utf-8")
    body = seed.split(f"{EPICS_BLOCK.begin}\n", 1)[1].split(EPICS_BLOCK.end, 1)[0]
    assert body == render_epics(Work((), (), ()))


def test_read_stories_reads_id_title_state_and_depends_on() -> None:
    text = (
        "# F9.9 \u2014 F\n\n## S4.5.9 \u2014 x\n\n"
        "**State:** Closed (2026-09-26) \u00b7 **Depends on:** S4.5.1, S5.2.4\n\n"
        "**Build:**\n\n## S4.5.10 \u2014 y `z`: w\n\n**State:** New\n"
    )
    assert read_stories(text) == (
        Story("S4.5.9", "x", "Closed (2026-09-26)", "S4.5.1, S5.2.4"),
        Story("S4.5.10", "y `z`: w", "New", ""),
    )
    assert STORY_HEADING_RE.match("## S1.2.3 \u2014 t")


def test_read_stories_ignores_fenced_code_and_stops_state_at_a_dot() -> None:
    text = (
        "## S1.1.1 \u2014 a\n\n"
        "**State:** Closed (2026-09-26) \u00b7 **Unblocked 2026-09-25:** pykit\n\n"
        "```markdown\n## S1.1.2 \u2014 example\n\n**State:** New\n```\n\n"
        "## S1.1.3 \u2014 no state line\n"
    )
    assert read_stories(text) == (
        Story("S1.1.1", "a", "Closed (2026-09-26)", ""),
        Story("S1.1.3", "no state line", "", ""),
    )


def test_read_stories_joins_a_wrapped_state_paragraph() -> None:
    text = (
        "## S1.1.5 \u2014 a\n\n"
        "**State:** New \u00b7 **Depends on:** S1.1.1, S1.1.2,\n"
        "S1.1.3, S1.1.4\n\n"
    )
    assert read_stories(text) == (
        Story("S1.1.5", "a", "New", "S1.1.1, S1.1.2, S1.1.3, S1.1.4"),
    )


def test_the_paragraph_ends_at_a_blank_line() -> None:
    text = (
        "## S1.1.5 \u2014 a\n\n"
        "**State:** New \u00b7 **Depends on:** S1.1.1,\n"
        "S1.1.2\n\n**Build:** S9.9.9\n"
    )
    assert read_stories(text) == (Story("S1.1.5", "a", "New", "S1.1.1, S1.1.2"),)


def test_a_label_split_across_lines_is_read() -> None:
    text = (
        "## S1.1.5 \u2014 a\n\n**State:** New \u00b7 **Depends\non:** S1.1.1, S1.1.2\n"
    )
    assert read_stories(text) == (Story("S1.1.5", "a", "New", "S1.1.1, S1.1.2"),)


def _feature_with(tmp_path: Path, body: str):
    work = _tree(
        tmp_path, {**VALID, "specs/epics/E1-E10/E1-x/F1.1-a.md": ACTIVE + body}
    )
    return next(f for f in work.features if f.id == "F1.1")


def test_render_stories_counts_links_and_dashes(tmp_path: Path) -> None:
    feature = _feature_with(
        tmp_path,
        "\n## S1.1.1 \u2014 `kiln new`: a | b\n\n**State:** Closed (2026-09-16)\n"
        "\n## S1.1.2 \u2014 Two\n\n**State:** New \u00b7 **Depends on:** S1.1.1\n"
        "\n## S1.1.3 \u2014 Three\n\n**State:** New\n",
    )
    body = render_stories(feature)
    assert body == (
        "\n**Stories:** 2 New \u00b7 1 Closed\n\n"
        "| Story | State | Depends on |\n| -- | -- | -- |\n"
        "| [S1.1.1 \u2014 `kiln new`: a \\| b](#s111-kiln-new-a-b) "
        "| Closed (2026-09-16) | \u2014 |\n"
        "| [S1.1.2 \u2014 Two](#s112-two) | New | S1.1.1 |\n"
        "| [S1.1.3 \u2014 Three](#s113-three) | New | \u2014 |\n\n"
    )
    _stable(STORIES_BLOCK, body)


def test_a_feature_without_stories_says_so(tmp_path: Path) -> None:
    body = render_stories(_feature_with(tmp_path, ""))
    assert body == "\nNo stories yet.\n\n"
    _stable(STORIES_BLOCK, body)


def test_a_hand_listed_file_backed_feature_is_reported(tmp_path: Path) -> None:
    files = {**VALID, E: EPIC_ROWS}
    docs = tmp_path / "docs"
    for name, text in files.items():
        (docs / name).parent.mkdir(parents=True, exist_ok=True)
        (docs / name).write_text(text, encoding="utf-8")
    findings = validate(load_work(docs), tmp_path)
    assert [f.code for f in findings] == ["docs.work-feature-table"] * 2
    assert findings[0].message == (
        "lists F1.1 by hand; its derived features table shows it"
    )


def test_a_pre_taxonomy_epic_still_needs_a_state_column(tmp_path: Path) -> None:
    epic = (
        "# E2 \u2014 Old\n\n" + TABLE + "| **State** | Closed |\n"
        "| **Start Date** | 2026-01-01 |\n| **Closed Date** | 2026-02-01 |\n\n"
        "| ID | Feature | Status |\n| -- | -- | -- |\n| F2.1 | Old | Closed |\n"
    )
    files = {**VALID, "specs/epics/E1-E10/E2-y/index.md": epic}
    assert codes(tmp_path, files) == ["docs.work-no-state-column"]


def test_a_state_column_is_not_needed_when_features_have_files(
    tmp_path: Path,
) -> None:
    epic = EPIC + "\n| ID | Feature | Status |\n| -- | -- | -- |\n| F9.9 | X | New |\n"
    assert codes(tmp_path, {**VALID, E: epic}) == []


def test_a_row_without_a_file_but_linking_one_is_still_compared(
    tmp_path: Path,
) -> None:
    rows = EPIC + (
        "\n| ID | Feature | State | Tags |\n| -- | -- | -- | -- |\n"
        "| [F1.9](F1.1-a.md) | A | New | |\n"
    )
    assert codes(tmp_path, {**VALID, E: rows}) == ["docs.work-state-mismatch"]


def test_render_features_lists_files_in_id_order(tmp_path: Path) -> None:
    def feature(fid: str, title: str, extra: str = "") -> str:
        return (
            f"# {fid} \u2014 {title}\n\n"
            + TABLE
            + "| **State** | New |\n| **Parent** | E1 |\n"
            + extra
            + "| **Predecessors** | none |\n\n## S1.1.1 \u2014 s\n\n**State:** Closed (2026-01-01)\n"
        )

    iteration = (
        "| **Iteration** | [r](../../../../releases/R1-R10/release-1/index.md) |\n"
    )
    work = _tree(
        tmp_path,
        {
            **VALID,
            "specs/epics/E1-E10/E1-x/F1.1-a.md": feature("F1.1", "A | B", iteration),
            "specs/epics/E1-E10/E1-x/F1.2-b.md": feature(
                "F1.2", "Later", "| **Tags** | deferred |\n| **Entry criteria** | x |\n"
            ),
            "specs/epics/E1-E10/E1-x/F1.10-c.md": feature("F1.10", "Tenth"),
        },
    )
    body = render_features(work, work.epics[0])
    assert body == (
        "\n| Feature | State | Iteration | Stories |\n| -- | -- | -- | -- |\n"
        "| [F1.1 \u2014 A \\| B](F1.1-a.md) | New | release-1 | 1 Closed |\n"
        "| [F1.2 \u2014 Later](F1.2-b.md) | New | deferred | 1 Closed |\n"
        "| [F1.10 \u2014 Tenth](F1.10-c.md) | New | \u2014 | 1 Closed |\n\n"
    )
    _stable(FEATURES_BLOCK, body)


def test_rows_inside_the_derived_fence_are_not_hand_written(
    tmp_path: Path,
) -> None:
    fenced = (
        EPIC
        + "\n<!-- BEGIN derived features -->\n\n| Feature | State | Iteration | Stories |\n"
        "| -- | -- | -- | -- |\n| [F1.1 \u2014 A](F1.1-a.md) | Active | release-1 | \u2014 |\n"
        "\n<!-- END derived features -->\n"
    )
    assert codes(tmp_path, {**VALID, E: fenced}) == []


def test_scope_link_text_is_the_title_with_pipes_escaped(
    tmp_path: Path,
) -> None:
    feature = ACTIVE.replace("# F1.1 \u2014 A", "# F1.1 \u2014 A | B")
    work = _tree(tmp_path, {**VALID, "specs/epics/E1-E10/E1-x/F1.1-a.md": feature})
    scope = render_scope(work, work.releases[0])
    assert (
        "| [F1.1 \u2014 A \\| B](../../../specs/epics/E1-E10/E1-x/F1.1-a.md) |" in scope
    )
    _stable(SCOPE_BLOCK, scope)


def _states(epic: str, feature: str, story: str | None = None) -> dict[str, str]:
    """A one-epic, one-feature tree in the given states, each page otherwise valid."""

    def dates(state: str) -> str:
        if state == "New":
            return ""
        closed = "| **Closed Date** | 2026-01-02 |\n" if state == "Closed" else ""
        return "| **Start Date** | 2026-01-01 |\n" + closed

    iteration = (
        "| **Iteration** | [release-1](../../../../releases/R1-R10/release-1/index.md) |\n"
        if feature != "New"
        else ""
    )
    epic_page = f"# E1 — Epic\n\n{TABLE}| **State** | {epic} |\n{dates(epic)}"
    if feature == "Closed":
        feature_dates = "| **Closed Date** | 2026-01-02 |\n"
    elif feature == "Active":
        feature_dates = "| **Start Date** | 2026-01-01 |\n"
    else:
        feature_dates = ""
    feature_page = (
        f"# F1.1 — A\n\n{TABLE}| **State** | {feature} |\n| **Parent** | E1 |\n"
        f"{iteration}{feature_dates}| **Predecessors** | — |\n"
    )
    if story is not None:
        feature_page += f"\nText.\n\n## S1.1.1 — A story\n\n**State:** {story}\n"
    return {E: epic_page, F1: feature_page, R: RELEASE}


@pytest.mark.parametrize(
    ("epic", "feature", "story", "path"),
    [
        ("New", "Active", None, E),
        ("New", "Closed", None, E),
        ("Closed", "New", None, E),
        ("Closed", "Active", None, E),
        ("Active", "New", "Active", F1),
        ("Active", "New", "Closed (2026-01-02)", F1),
        ("Active", "Closed", "New", F1),
        ("Active", "Closed", "Active", F1),
    ],
)
def test_a_state_contradicting_its_work_is_reported(
    tmp_path: Path, epic: str, feature: str, story: str | None, path: str
) -> None:
    docs = tmp_path / "docs"
    for name, text in _states(epic, feature, story).items():
        (docs / name).parent.mkdir(parents=True, exist_ok=True)
        (docs / name).write_text(text, encoding="utf-8")
    findings = validate(load_work(docs), tmp_path)
    assert [f.code for f in findings] == ["docs.state-contradicts-work"]
    assert findings[0].path == f"docs/{path}"


@pytest.mark.parametrize(
    ("epic", "feature", "story"),
    [
        ("New", "New", "New"),
        ("Active", "Active", "Closed (2026-01-02)"),
        ("Active", "New", None),
        ("Closed", "Closed", "Closed (2026-01-02)"),
        ("Closed", "Closed", "Removed"),
        ("New", "New", "Removed"),
    ],
)
def test_states_that_agree_report_nothing(
    tmp_path: Path, epic: str, feature: str, story: str | None
) -> None:
    assert codes(tmp_path, _states(epic, feature, story)) == []


def test_a_removed_feature_is_ignored(tmp_path: Path) -> None:
    files = _states("Closed", "Removed")
    assert codes(tmp_path, files) == []


def test_a_hand_written_row_counts_as_a_feature(tmp_path: Path) -> None:
    epic = (
        f"# E1 — Epic\n\n{TABLE}| **State** | Closed |\n"
        "| **Start Date** | 2026-01-01 |\n| **Closed Date** | 2026-01-02 |\n\n"
        "| ID | Scope | State |\n| -- | -- | -- |\n| F1.1 | A | Closed |\n"
        "| F1.2 | B | New |\n"
    )
    assert codes(tmp_path, {E: epic, R: RELEASE}) == ["docs.state-contradicts-work"]


_DEFERRED_EPIC = (
    "# E9 — Nine\n\n"
    + TABLE
    + "| **State** | New |\n\n"
    + "| ID | Feature | State | Tags |\n| -- | -- | -- | -- |\n"
    + "| F9.1 | A | New | deferred |\n"
)


def _board_with_criteria(tmp_path: Path, criteria: str) -> str:
    epic = _DEFERRED_EPIC.replace(
        "| **State** | New |\n",
        f"| **State** | New |\n| **Entry criteria** | {criteria} |\n",
        1,
    )
    return render_board(_tree(tmp_path, {"specs/epics/E1-E10/E9-x/index.md": epic}))


def test_relative_link_is_rebased(tmp_path: Path) -> None:
    board = _board_with_criteria(tmp_path, "[E8](../E8-y/index.md) is done")
    assert "| [E8](epics/E1-E10/E8-y/index.md) is done |\n" in board


def test_anchor_and_absolute_are_kept_or_rebased(tmp_path: Path) -> None:
    board = _board_with_criteria(
        tmp_path, "[a](#s) [b](https://x.io/p) [c](/x) [d](mailto:a@b.c)"
    )
    assert (
        "| [a](epics/E1-E10/E9-x/index.md#s) [b](https://x.io/p) [c](/x) [d](mailto:a@b.c) |\n"
        in board
    )


def test_rebased_board_passes_doctor(tmp_path: Path) -> None:
    from rn_forge.kiln.modules.docs.site import check_site

    files = {
        "specs/epics/E1-E10/E8-y/index.md": "# E8 — Eight\n",
        "specs/epics/E1-E10/E9-x/index.md": _DEFERRED_EPIC.replace(
            "| **State** | New |\n",
            "| **State** | New |\n| **Entry criteria** | [E8](../E8-y/index.md) is done |\n",
            1,
        ),
    }
    work = _tree(tmp_path, files)
    (tmp_path / "mkdocs.yml").write_text("site_name: demo\n", encoding="utf-8")
    index = tmp_path / "docs/specs/index.md"
    body = render_board(work)
    index.write_text(
        f"# Specs\n\n{BOARD_BLOCK.begin}\n{body}{BOARD_BLOCK.end}\n", encoding="utf-8"
    )
    findings = [
        f for f in check_site(tmp_path) if f.path == str(index) and "link" in f.code
    ]
    assert findings == []


def test_release_page_may_link_its_security_evidence(tmp_path: Path) -> None:
    shipped = RELEASE.replace(
        "in progress |",
        "shipped |\n| **Finish Date** | 2026-02-02 |",
    )
    row = "| **Security Evidence** | [security.md](security.md) |\n"
    after = {**VALID, R: shipped + row}
    assert codes(tmp_path / "a", after) == []
    before = {**VALID, R: RELEASE.replace("| **Status**", row + "| **Status**")}
    assert codes(tmp_path / "b", before) == ["docs.work-key-order"]


_RANGED = {
    "specs/epics/E1-E10/E3-three/index.md": _epic(3, "New", title="Three"),
    "specs/epics/E1-E10/E3-three/F3.1-a.md": ACTIVE,
    "specs/epics/E11-E20/E12-twelve/index.md": _epic(12, "New", title="Twelve"),
    "releases/R1-R10/release-1/index.md": RELEASE,
}


def test_load_work_reads_epics_in_range_folders(tmp_path: Path) -> None:
    work = _tree(tmp_path, _RANGED)
    assert [e.dir for e in work.epics] == ["E1-E10/E3-three", "E11-E20/E12-twelve"]
    assert [f.epic_dir for f in work.features] == ["E1-E10/E3-three"]


def test_derived_links_carry_the_range_segment(tmp_path: Path) -> None:
    work = _tree(tmp_path, _RANGED)
    assert "epics/E11-E20/E12-twelve/index.md" in render_board(work)
    assert "(E1-E10/E3-three/index.md)" in render_epics(work)
    assert "(F3.1-a.md)" in render_features(work, work.epics[0])
    assert "epics/E1-E10/E3-three/F3.1-a.md" in render_scope(work, work.releases[0])


_RANGED_FEATURE = (
    "# F1.1 — A\n\n" + TABLE + "| **State** | Active |\n| **Parent** | E1 |\n"
    "| **Iteration** | [Release 12](../../../../releases/R11-R20/release-12/index.md) |\n"
    "| **Predecessors** | none |\n"
)
_RANGED_TREE = {
    "specs/epics/E1-E10/E1-a/index.md": EPIC,
    "specs/epics/E1-E10/E1-a/F1.1-b.md": _RANGED_FEATURE,
    "releases/release-0/index.md": "# Release 0\n\n"
    + TABLE
    + "| **Status** | shipped |\n",
    "releases/R1-R10/release-3/index.md": "# Release 3\n\n"
    + TABLE
    + "| **Status** | shipped |\n",
    "releases/R11-R20/release-12/index.md": "# Release 12\n\n"
    + TABLE
    + "| **Status** | in progress |\n",
}


def test_load_work_reads_release_ranges(tmp_path: Path) -> None:
    work = _tree(tmp_path, _RANGED_TREE)
    assert [r.dir for r in work.releases] == [
        "release-0",
        "R1-R10/release-3",
        "R11-R20/release-12",
    ]
    assert [r.number for r in work.releases] == [0, 3, 12]
    assert work.features[0].iteration == "release-12"


def test_board_and_scope_link_ranged_releases(tmp_path: Path) -> None:
    work = _tree(tmp_path, _RANGED_TREE)
    board = render_board(work)
    assert (
        "| [Release 12](../releases/R11-R20/release-12/index.md) | in progress | 1 Active |"
        in board
    )
    release = next(r for r in work.releases if r.number == 12)
    scope = render_scope(work, release)
    assert "F1.1" in scope
    assert "(../../../specs/epics/E1-E10/E1-a/F1.1-b.md)" in scope
