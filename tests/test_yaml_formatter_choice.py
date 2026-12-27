"""The YAML formatter is chosen, and the choice is recorded."""

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.docs
ADR = ROOT / "docs/adr/ADR-0021.md"
ADR_INDEX = ROOT / "docs/adr/index.md"


def test_the_adr_is_accepted():
    adr = ADR.read_text(encoding="utf-8")
    assert re.search(r"^\*\*Status:\*\* accepted \(", adr, re.MULTILINE)
    assert "stays proposed" not in adr
    row = next(line for line in ADR_INDEX.read_text().splitlines() if "[0021]" in line)
    assert "(proposed)" not in row


def test_the_adr_names_the_installed_formatter():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert any(
        e.startswith("google-yamlfmt>=") for e in project["dependency-groups"]["dev"]
    )
    assert "google-yamlfmt" in ADR.read_text(encoding="utf-8")
