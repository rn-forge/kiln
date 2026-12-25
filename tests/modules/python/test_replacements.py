"""The replacement map: read from each pykit package, filtered by floor."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from rn_forge.kiln.modules.python import replacements
from rn_forge.kiln.modules.python.replacements import Replacement

ROOTS = {
    "rn_forge.commons": "rn-forge-commons",
    "rn_forge.cli": "rn-forge-cli",
    "rn_forge.tooling": "rn-forge-tooling",
}


def _write(tmp_path: Path, root: str, text: str) -> None:
    directory = tmp_path / root
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "replaces.toml").write_text(text, encoding="utf-8")


def _entry(name: str, since: str = "0.1.0", extra: str = "") -> str:
    return (
        f'[[replace]]\nname = "{name}"\nuse = "u.{name}"\nsince = "{since}"\n{extra}\n'
    )


@pytest.fixture
def fake_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Callable[[], None]:
    def install() -> None:
        monkeypatch.setattr(replacements, "files", lambda root: tmp_path / root)

    return install


def test_load_map_reads_each_package_in_order(
    tmp_path: Path, fake_files: Callable[[], None]
) -> None:
    _write(tmp_path, "rn_forge.tooling", "schema = 1\n" + _entry("t.one"))
    _write(
        tmp_path,
        "rn_forge.commons",
        "schema = 1\n" + _entry("c.one") + _entry("c.two", extra='distribution = "x"'),
    )
    _write(tmp_path, "rn_forge.cli", "schema = 1\n" + _entry("l.one"))
    fake_files()
    loaded = replacements.load_map()
    assert [(r.name, r.package, r.distribution) for r in loaded] == [
        ("c.one", "rn-forge-commons", None),
        ("c.two", "rn-forge-commons", "x"),
        ("l.one", "rn-forge-cli", None),
        ("t.one", "rn-forge-tooling", None),
    ]


def test_load_map_skips_a_package_without_the_file(
    tmp_path: Path, fake_files: Callable[[], None]
) -> None:
    _write(tmp_path, "rn_forge.commons", "schema = 1\n" + _entry("c.one"))
    (tmp_path / "rn_forge.cli").mkdir()
    fake_files()
    assert [r.name for r in replacements.load_map()] == ["c.one"]


def test_load_map_skips_a_package_that_is_not_installed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _write(tmp_path, "rn_forge.commons", "schema = 1\n" + _entry("c.one"))

    def fake(root: str) -> Path:
        if root == "rn_forge.cli":
            raise ModuleNotFoundError(root)
        return tmp_path / root

    monkeypatch.setattr(replacements, "files", fake)
    assert [r.name for r in replacements.load_map()] == ["c.one"]


def test_load_map_rejects_an_unknown_schema(
    tmp_path: Path, fake_files: Callable[[], None]
) -> None:
    _write(tmp_path, "rn_forge.cli", "schema = 2\n" + _entry("l.one"))
    fake_files()
    with pytest.raises(ValueError, match=r"rn-forge-cli.*schema"):
        replacements.load_map()


def test_load_map_keeps_the_first_entry_for_a_repeated_name(
    tmp_path: Path, fake_files: Callable[[], None]
) -> None:
    _write(tmp_path, "rn_forge.commons", "schema = 1\n" + _entry("dup"))
    _write(tmp_path, "rn_forge.cli", "schema = 1\n" + _entry("dup"))
    fake_files()
    loaded = replacements.load_map()
    assert [(r.name, r.package) for r in loaded] == [("dup", "rn-forge-commons")]


def _replacement(since: str, package: str = "rn-forge-commons") -> Replacement:
    return Replacement("n", "u", since, None, package)


def test_applicable_keeps_an_entry_at_or_below_the_floor() -> None:
    entry = _replacement("0.11.0")
    assert replacements.applicable([entry], {"rn-forge-commons": "0.11.0"}) == (entry,)
    assert replacements.applicable([entry], {"rn-forge-commons": "0.12.0"}) == (entry,)
    assert replacements.applicable([entry], {"rn-forge-commons": "0.10.9"}) == ()


def test_applicable_drops_an_entry_of_an_undeclared_package() -> None:
    entry = _replacement("0.1.0", "rn-forge-cli")
    assert replacements.applicable([entry], {"rn-forge-commons": "9.0.0"}) == ()


def test_applicable_compares_versions_numerically() -> None:
    assert replacements.applicable(
        [_replacement("0.9.0")], {"rn-forge-commons": "0.10.0"}
    )
    assert not replacements.applicable(
        [_replacement("0.10.0")], {"rn-forge-commons": "0.9.0"}
    )


def test_the_installed_map_loads() -> None:
    entries = replacements.load_map()
    assert entries
    assert {entry.package for entry in entries} <= {
        "rn-forge-commons",
        "rn-forge-cli",
        "rn-forge-tooling",
    }
