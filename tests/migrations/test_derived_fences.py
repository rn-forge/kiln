"""Tests for rn_forge.kiln.migrations.derived_fences."""

from __future__ import annotations

from pathlib import Path

from tests.migrations.support import context

from rn_forge.kiln.migrations import derived_fences
from rn_forge.kiln.modules.docs import generate

TABLE = "|  |  |\n| -- | -- |\n"
BOARD = "<!-- BEGIN derived board -->\n<!-- END derived board -->\n"
EPIC = "# E1 — Epic\n\n" + TABLE + "| **State** | New |\n"
ROW = "| **Predecessors** | none |\n"
FEATURE = (
    "# F1.1 — A\n\n" + TABLE + "| **State** | New |\n| **Parent** | E1 |\n"
    "| **Iteration** | [Release 1](../../../../releases/release-1/index.md) |\n" + ROW
)
STORIES = "<!-- BEGIN derived stories -->\n<!-- END derived stories -->"
STORY = "\n## S1.1.1 — One\n\n**State:** New\n"
SCOPE = "## Scope\n\n<!-- BEGIN derived scope -->\n<!-- END derived scope -->\n"
RELEASE = "# Release 1\n\n" + TABLE + "| **Status** | planned |\n\n" + SCOPE
PAGES = "docs__specs__epics__E1-E10__E1-x__"


def _specs(repo, **extra: str):
    return repo(
        docs="mkdocs",
        **{
            "docs__specs__index.md": f"# Specs\n\n{BOARD}",
            f"{PAGES}index.md": EPIC,
            f"{PAGES}F1.1-a.md": FEATURE + STORY,
            "docs__releases__release-1__index.md": RELEASE,
            **extra,
        },
    )


def _feature(root: Path) -> Path:
    return root / "docs/specs/epics/E1-E10/E1-x/F1.1-a.md"


def test_a_feature_without_a_fence_gets_one_after_its_table(
    repo, tmp_path: Path
) -> None:
    root = _specs(repo)
    assert "docs.stories-markers" in [f.code for f in generate.stale(root)]
    done = derived_fences.migrate(context(root, tmp_path))
    assert done.written == {
        Path("docs/specs/epics/E1-E10/E1-x/F1.1-a.md"),
        Path("docs/specs/epics/E1-E10/E1-x/index.md"),
    }
    text = _feature(root).read_text("utf-8")
    table_end = text.index(ROW) + len(ROW)
    assert text[table_end:].startswith("\n" + STORIES.split("\n")[0] + "\n")
    generate.generate(root)
    assert generate.stale(root) == []
    assert derived_fences.migrate(context(root, tmp_path)).written == frozenset()


def test_a_dry_run_reports_the_pages_and_writes_nothing(repo, tmp_path: Path) -> None:
    root = _specs(repo)
    before = _feature(root).read_bytes()
    done = derived_fences.migrate(context(root, tmp_path, dry_run=True))
    assert Path("docs/specs/epics/E1-E10/E1-x/F1.1-a.md") in done.written
    assert _feature(root).read_bytes() == before


def test_a_page_without_a_metadata_table_is_left_alone(repo, tmp_path: Path) -> None:
    root = _specs(repo, **{f"{PAGES}F1.1-a.md": "# F1.1 — A\n" + STORY})
    done = derived_fences.migrate(context(root, tmp_path))
    assert Path("docs/specs/epics/E1-E10/E1-x/F1.1-a.md") not in done.written


def test_a_half_fence_is_left_alone(repo, tmp_path: Path) -> None:
    body = FEATURE + "\n<!-- BEGIN derived stories -->\n" + STORY
    root = _specs(repo, **{f"{PAGES}F1.1-a.md": body})
    derived_fences.migrate(context(root, tmp_path))
    assert _feature(root).read_text("utf-8") == body


def test_a_repository_without_a_board_fence_is_left_alone(repo, tmp_path: Path) -> None:
    root = _specs(repo, **{"docs__specs__index.md": "# Specs\n"})
    assert derived_fences.migrate(context(root, tmp_path)).written == frozenset()


def test_other_docs_profiles_are_left_alone(repo, tmp_path: Path) -> None:
    root = _specs(repo)
    done = derived_fences.migrate(context(root, tmp_path, docs="none"))
    assert done.written == frozenset()


def test_generate_reports_a_missing_fence_and_leaves_the_page(repo) -> None:
    root = _specs(repo)
    before = _feature(root).read_bytes()
    _, findings = generate.generate(root)
    marker = next(f for f in findings if f.code == "docs.stories-markers")
    assert (
        marker.message
        == "has no derived stories fence — run `task kiln:apply` to add it"
    )
    assert _feature(root).read_bytes() == before
