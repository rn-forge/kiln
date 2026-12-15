"""`kiln new --archetype docs-site`: a docs site with no code."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "path",
    [
        "src",
        ".importlinter",
        "sonar-project.properties",
        ".github/workflows/_release.yml",
        "docs/adr/kiln",
        "docs/runbooks/adding-a-package.md",
        "docs/reference/python-api.md",
        "docs/runbooks/releasing.md",
    ],
)
def test_a_docs_site_repository_has_no_code_files(
    rendered: Callable[[str], Path], path: str
) -> None:
    assert not (rendered("docs-site") / path).exists()


def test_a_docs_site_repository_renders_its_docs_and_instructions(
    rendered: Callable[[str], Path],
) -> None:
    root = rendered("docs-site")
    for path in (
        "README.md",
        "AGENTS.md",
        "docs/index.md",
        "mkdocs.yml",
        "Taskfile.yml",
        ".github/workflows/ci.yml",
        ".rn-forge/kiln/standard.md",
    ):
        assert (root / path).is_file(), path


def test_a_docs_site_pyproject_has_no_dependencies(
    rendered: Callable[[str], Path],
) -> None:
    document = tomllib.loads(
        (rendered("docs-site") / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert not document.get("project", {}).get("dependencies")


def test_a_docs_site_config_records_no_sonar_and_no_release(
    rendered: Callable[[str], Path],
) -> None:
    config = tomllib.loads(
        (rendered("docs-site") / ".rn-forge/kiln/config.toml").read_text("utf-8")
    )
    assert config["ci"]["sonar"] is False
    assert config["ci"]["release"] == "none"
    assert "profile" not in config.get("docs", {})
