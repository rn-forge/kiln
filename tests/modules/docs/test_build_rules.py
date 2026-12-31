"""Which gate the spec rules ask a story's builder to run."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.docs import DOCS
from tests.conftest import write_config

ROOT = Path(__file__).resolve().parents[3]
RULES = "docs/specs/_structure.md"
QUICK = "`task validate:quick`"
FULL = "`task validate`"
WITH_CODE = [a for a in ArchetypeName if a != ArchetypeName.DOCS_SITE]


def _page(tmp_path: Path, archetype: str) -> str:
    kwargs: dict[str, Any] = {}
    if archetype in (ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP):
        kwargs["backend"] = "fastapi"
    if archetype == ArchetypeName.PYTHON_WEB_APP:
        kwargs["frontend"] = "angular"
    if archetype == ArchetypeName.DOCS_SITE:
        kwargs["sonar"] = False
    root = write_config(tmp_path / archetype, archetype, name="demo", **kwargs)
    artifacts = {a.key: a for a in DOCS.artifacts(load_config(root), root)}
    return artifacts[RULES].content


def _item(page: str, title: str) -> str:
    """The list item opening with *title*, its whitespace collapsed."""
    body = page.split(f"- **{title}:**")[1].split("\n- **")[0]
    return " ".join(body.split())


def _brief_validation(page: str) -> list[str]:
    """The numbered lines of the brief template's `## Validation`."""
    body = page.split("\n## Validation\n")[1].split("\n## Review re-run\n")[0]
    return [line for line in body.splitlines() if line.startswith("1. ")]


@pytest.mark.parametrize("archetype", WITH_CODE)
def test_the_build_rules_name_the_quick_gate(tmp_path: Path, archetype: str) -> None:
    page = _page(tmp_path, archetype)
    split = _item(page, "Validation is split")
    assert f"the implementer runs {QUICK} in its worktree" in split
    assert f"brings in other work, whoever rebased runs {QUICK} again." in split
    full = _item(page, "The full gate comes later")
    assert FULL in full
    assert "Whoever merges the last of them runs it" in full
    assert "before every push" in full
    assert _brief_validation(page)[-1] == f"1. {QUICK}"


def test_a_docs_site_builds_with_the_only_gate_it_has(tmp_path: Path) -> None:
    page = _page(tmp_path, ArchetypeName.DOCS_SITE)
    assert "validate:quick" not in page
    assert "slow" not in page
    assert _brief_validation(page)[-1] == f"1. {FULL}"
    split = _item(page, "Validation is split")
    assert f"brings in other work, whoever rebased runs {FULL} again." in split


@pytest.mark.parametrize("archetype", list(ArchetypeName))
def test_the_rules_leave_no_template_syntax(tmp_path: Path, archetype: str) -> None:
    page = _page(tmp_path, archetype)
    assert "{%" not in page
    assert "{{" not in page


@pytest.mark.docs
def test_kiln_s_own_steps_name_both_gates() -> None:
    text = (ROOT / "docs/specs/index.md").read_text(encoding="utf-8")
    section = text.split("\n## Building a story\n")[1].split("\n## ")[0]
    assert QUICK in section
    assert FULL in section
