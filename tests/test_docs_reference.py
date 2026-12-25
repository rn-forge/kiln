"""`docs/reference/standard-repo.md` describes the instruction-file split."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from rn_forge.kiln import archetypes, checks
from rn_forge.kiln.constants import BACKUPS_KEPT

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.docs
REFERENCE = ROOT / "docs/reference/standard-repo.md"


def _text() -> str:
    return " ".join(REFERENCE.read_text(encoding="utf-8").split())


def test_the_reference_matches() -> None:
    text = _text()
    assert "split by audience" in text
    assert (
        "`AGENTS.md` and `CLAUDE.md` are owner files, and kiln writes neither body"
        in text
    )
    assert "the bodies of `AGENTS.md`" not in text
    assert "`AGENTS.md` points at it" not in text


def test_the_reference_lists_the_yaml_check() -> None:
    text = _text()
    assert text.count("quality:lint:yaml") >= 2
    assert "every YAML file outside" in text


def test_the_reference_states_the_backups_kept() -> None:
    assert f"kiln keeps the {BACKUPS_KEPT} newest backup folders" in _text()


def test_reference_dependency_table_matches_manifests() -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    section = (
        text.split("## 3. The dependency set")[1]
        .split("## 4. The import boundary")[0]
        .split("### Where the version lives")[0]
    )
    rows = [line for line in section.splitlines() if line.startswith("| ")]
    for name in archetypes.shipped():
        matching = [r for r in rows if f"`{name}`" in r.split("|")[1]]
        assert matching, name
        dependencies = archetypes.load(name).dependencies
        for row in matching:
            for dependency in [*dependencies.required, *dependencies.allowed]:
                assert f"`{dependency}`" in row, (name, dependency)
            backend = re.search(r'backend = "(\w+)"', row.split("|")[1])
            if backend:
                assert f"`rn-forge-{backend.group(1)}`" in row, (name, row)


def _section_five() -> str:
    return _text().split("## 5. ")[1].split("## 6. ")[0].lower()


def test_the_reference_names_every_doctor_check() -> None:
    text = _text()
    section = _section_five()
    owned, quality = section.split("the quality checks")
    owned = owned.split("the ownership checks")[1]
    for check in checks.CHECKS:
        assert f"`{check.name}`" in text, check.name
        listed = owned if check.scope == "ownership" else quality
        assert f"`{check.name}`" in listed, check.name


def test_the_reference_states_no_check_count() -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    section = text.split("## 5. ")[1].split("## 7. ")[0]
    number = re.compile(
        r"(?i)\b(four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen"
        r"|fourteen|fifteen)\b"
    )
    assert number.findall(section) == []


def test_the_reference_names_the_cli_extension_keys() -> None:
    text = _text()
    assert "[lifecycle.commands.install]" in text
    assert "[lifecycle.commands.repair]" in text
    assert '# extend = "my_tool.cli:root"' in text
    assert (
        "as written, `extend` and `[lifecycle.commands.<name>]` included, "
        "and does not validate them"
    ) in text
