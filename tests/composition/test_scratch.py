"""The temporary copy of a repository a dry run plans against."""

from __future__ import annotations

from pathlib import Path

from rn_forge.kiln.composition.scratch import copy_repository


def _links(folder: Path) -> list[Path]:
    return [
        path / name
        for path, directories, files in folder.walk()
        for name in (*directories, *files)
        if (path / name).is_symlink()
    ]


def _write(path: Path, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_no_link_in_the_copy_leads_out(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    inside = _write(root / "sub/inside.md")
    outside = _write(tmp_path / "outside.md")
    far = tmp_path / "far/folder"
    _write(far / "page.md")
    (far / "back").symlink_to(far.parent)
    links = {
        "relative-inside": "sub/inside.md",
        "absolute-inside": inside,
        "relative-outside": "../outside.md",
        "absolute-outside": outside,
        "directory-outside": far,
        "dangling": tmp_path / "gone",
        "a": "b",
        "b": "a",
        "parent": "..",
        "sub/up": "..",
        "sub/higher": "../..",
    }
    for name, target in links.items():
        (root / name).symlink_to(target)
    scratch = tmp_path / "scratch"
    scratch.mkdir()

    copy = copy_repository(root, scratch, ())

    assert copy == scratch / "tree" / "repo"
    assert all((copy / name).is_symlink() for name in links)
    found = _links(scratch)
    assert len(found) > len(links)
    for link in found:
        assert link.resolve().is_relative_to(scratch.resolve()), link


def test_a_linked_file_keeps_its_content(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root / "inside.md", "in")
    _write(tmp_path / "outside.md", "out")
    (root / "one").symlink_to("inside.md")
    (root / "two").symlink_to("../outside.md")
    (root / "three").symlink_to("../outside.md")
    scratch = tmp_path / "scratch"
    scratch.mkdir()

    copy = copy_repository(root, scratch, ())

    assert (copy / "one").read_text(encoding="utf-8") == "in"
    assert (copy / "one").resolve() == (copy / "inside.md").resolve()
    assert (copy / "two").read_text(encoding="utf-8") == "out"
    assert (copy / "two").resolve() == (copy / "three").resolve()


def test_a_linked_directory_outside_is_copied(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    _write(tmp_path / "far/page.md", "far")
    (root / "linked").symlink_to(tmp_path / "far")
    scratch = tmp_path / "scratch"
    scratch.mkdir()

    copy = copy_repository(root, scratch, ())

    assert (copy / "linked").is_symlink()
    assert (copy / "linked/page.md").read_text(encoding="utf-8") == "far"


def test_names_left_out_are_not_copied(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root / ".venv/lib.py")
    _write(root / "kept.md")
    scratch = tmp_path / "scratch"
    scratch.mkdir()

    copy = copy_repository(root, scratch, (".venv",))

    assert (copy / "kept.md").is_file()
    assert not (copy / ".venv").exists()
