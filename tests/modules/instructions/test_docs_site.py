"""The documents of a `docs-site` repository describe a repository with no code."""

from __future__ import annotations

from pathlib import Path

from tests.modules.instructions.test_artifacts import (
    BLOCK_KEY,
    STANDARD,
    _new,
    _rendered,
    _root,
)

DOCS_SITE_VERBS = "setup validate lint format build clean"


def test_docs_site_standard_names_the_archetype_and_no_code_tooling(
    tmp_path: Path,
) -> None:
    standard = _rendered(_root(tmp_path, "docs-site"))[STANDARD]
    assert "- **Archetype:** `docs-site`" in standard
    for token in ("pyright", "pytest", "import-linter", "python-app"):
        assert token not in standard, token


def test_docs_site_block_and_readme_describe_a_docs_only_repository(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path, "docs-site")
    block = _rendered(root)[BLOCK_KEY]
    assert "- **Archetype:** `docs-site`" in block
    assert DOCS_SITE_VERBS in block
    for token in ("pyright", "pytest", "import-linter"):
        assert token not in block, token
    readme = (root / "README.md").read_text(encoding="utf-8")
    for token in ("pyright", "pytest", "python-app", "src/"):
        assert token not in readme, token
