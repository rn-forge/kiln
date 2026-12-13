"""Tests for rn_forge.kiln.modules.docs.links."""

from __future__ import annotations

from rn_forge.kiln.modules.docs import links


def test_rebase_moves_a_relative_link_to_the_new_frame() -> None:
    assert (
        links.rebase("../E6-x/index.md#a", "epics/E1-E10/E5-y", "")
        == "epics/E1-E10/E6-x/index.md#a"
    )


def test_rebase_keeps_external_absolute_and_anchor_links() -> None:
    for target in ("https://x.org/a", "mailto:a@b.c", "/abs/page.md", "#top", ""):
        assert links.rebase(target, "a/b", "c") == target


def test_rebase_leaves_an_unmoved_link_as_written() -> None:
    assert links.rebase("./a.md", "d", "d") == "./a.md"


def test_rebase_applies_the_move() -> None:
    def move(path: str) -> str:
        return path.replace("old", "new")

    assert links.rebase("../old/p.md", "x/y", "x/y", move=move) == "../new/p.md"
    assert links.rebase("old/", "x", "x/z", move=move) == "../new/"


def test_rewrite_targets_skips_fences_and_rewrites_reference_definitions() -> None:
    text = "[a](one.md) text\n```\n[b](two.md)\n```\n[ref]: three.md\n"
    got = links.rewrite_targets(text, lambda target: "X/" + target)
    assert got == "[a](X/one.md) text\n```\n[b](two.md)\n```\n[ref]: X/three.md\n"


def test_local_paths_drops_anchors_and_external_links() -> None:
    text = "[a](a.md#x) [b](https://x.org) [c](#only) [d](d/e.md)"
    assert links.local_paths(text) == ("a.md", "d/e.md")
