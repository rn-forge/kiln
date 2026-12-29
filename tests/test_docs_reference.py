"""The reference pages and the decision log match what they describe."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import get_args

import pytest
import yaml
from rn_forge.cli.surface import CliSurface
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils
from rn_forge.tooling.cli.lifecycle import LifecycleSurface

from rn_forge.kiln import archetypes, checks
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.composition.registry import builtin
from rn_forge.kiln.constants import BACKUPS_KEPT
from rn_forge.kiln.devops import cli
from rn_forge.kiln.modules.cicd.config import CiConfig

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.docs
REFERENCE = ROOT / "docs/reference/standard-repo.md"


def _text() -> str:
    return " ".join(REFERENCE.read_text(encoding="utf-8").split())


def _section(number: int) -> str:
    """One numbered section of the reference, line breaks kept."""
    text = REFERENCE.read_text(encoding="utf-8")
    heading = f"\n## {number}. "
    assert heading in text, heading
    return text.split(heading)[1].split(f"\n## {number + 1}. ")[0]


def test_the_reference_names_the_instruction_files() -> None:
    section = _section(2)
    for name in ("`AGENTS.md`", "`CLAUDE.md`"):
        assert name in section, name
    text = _text()
    assert "the bodies of `AGENTS.md`" not in text
    assert "`AGENTS.md` points at it" not in text


def test_the_reference_lists_the_yaml_check() -> None:
    assert _text().count("quality:lint:yaml") >= 2


def test_the_reference_states_the_backups_kept() -> None:
    needles = (".rn-forge/kiln/backups/", "newest")
    paragraphs = [
        paragraph
        for paragraph in REFERENCE.read_text(encoding="utf-8").split("\n\n")
        if all(needle in paragraph for needle in needles)
    ]
    assert paragraphs, f"no paragraph holds {needles}"
    assert any(re.search(rf"\b{BACKUPS_KEPT}\b", p) for p in paragraphs)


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


def test_the_reference_names_every_doctor_check() -> None:
    section = _section(5)
    for check in checks.CHECKS:
        assert f"`{check.name}`" in section, check.name


def test_the_reference_names_the_cli_extension_keys() -> None:
    text = _text()
    assert "[lifecycle.commands.install]" in text
    assert "[lifecycle.commands.repair]" in text
    assert '# extend = "my_tool.cli:root"' in text


def _config_example() -> str:
    section = REFERENCE.read_text(encoding="utf-8").split("## 9. Configuration")[1]
    return section.split("```toml\n")[1].split("```")[0]


def _config_document() -> dict[str, object]:
    return DocumentUtils.loads(_config_example(), ConfigFormat.TOML)


def test_the_config_example_loads() -> None:
    ConfigManager().validate(_config_document(), source="x")


def test_the_config_example_s_cli_tables_load() -> None:
    document = _config_document()
    CliSurface.load(document)
    LifecycleSurface.load(document)


def test_the_config_example_lists_every_release_value() -> None:
    (line,) = [
        line for line in _config_example().splitlines() if line.startswith("release =")
    ]
    listed = {value.strip() for value in line.split("#", 1)[1].split("|")}
    annotation = CiConfig.model_fields["release"].annotation
    (literal,) = [arg for arg in get_args(annotation) if arg is not type(None)]
    assert listed == set(get_args(literal))


def _section_six() -> str:
    return _text().split("## 6. ")[1].split("| Code prefix")[0]


def test_the_reference_names_every_module() -> None:
    section = _section_six()
    for module in builtin().modules:
        assert f"`{module.name}`" in section, module.name


def test_the_reference_describes_every_quality_check_in_section_six() -> None:
    section = _section_six()
    for check in checks.CHECKS:
        if check.scope == "quality":
            assert f"`{check.name}`" in section, check.name


_RETIRED_CLAIMS = (
    "tests/fixtures/golden/",
    'ownership = "repository"',
    "the body of `mkdocs.yml`",
    "refuses one in a publish job",
    "does not yet wait on",
    "The list is config",
)


def test_the_standard_makes_no_retired_claim() -> None:
    rendered = sorted(
        ROOT.glob("tests/fixtures/snapshots/*/.rn-forge/kiln/standard.md")
    )
    assert rendered
    for page in [REFERENCE, *rendered]:
        text = " ".join(page.read_text(encoding="utf-8").split())
        for claim in _RETIRED_CLAIMS:
            assert claim not in text, (page.relative_to(ROOT).as_posix(), claim)


def _subcommands(parser: argparse.ArgumentParser) -> list[str]:
    names: list[str] = []
    for action in parser._actions:  # pyright: ignore[reportPrivateUsage]
        choices = action.choices
        if not isinstance(choices, dict):
            continue
        for name, child in choices.items():
            nested = _subcommands(child)
            names += [f"{name} {step}" for step in nested] if nested else [name]
    return names


def test_every_devops_subcommand_has_a_row() -> None:
    text = (ROOT / "docs/reference/kiln-devops.md").read_text(encoding="utf-8")
    table = text.split("| Subcommand |")[1].split("\n\n")[0]
    cells = [
        line.split("|")[1].strip().replace("`", "") for line in table.splitlines()[2:]
    ]
    names = _subcommands(cli._parser())  # pyright: ignore[reportPrivateUsage]
    missing = [
        name
        for name in names
        if not any(cell == name or cell.startswith(f"{name} ") for cell in cells)
    ]
    assert missing == []


def test_the_task_page_lists_every_public_kiln_verb() -> None:
    snapshot = ROOT / "tests/fixtures/snapshots/python-lib/tasks/kiln.yml"
    tasks = yaml.safe_load(snapshot.read_text(encoding="utf-8"))["tasks"]
    page = (ROOT / "docs/architecture/tasks.md").read_text(encoding="utf-8")
    missing = [
        name
        for name, task in tasks.items()
        if not task.get("internal") and f"`kiln:{name}`" not in page
    ]
    assert missing == []


def test_the_decision_log_lists_every_record_once() -> None:
    folder = ROOT / "docs/adr"
    index = (folder / "index.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| \[(\d{4})\]\(ADR-\1\.md\) \|", index, re.MULTILINE)
    assert sorted(rows) == sorted(path.stem[4:] for path in folder.glob("ADR-*.md"))
