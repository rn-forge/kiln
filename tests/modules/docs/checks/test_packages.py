"""`docs-structure` holds package docs sites to their shape (kiln ADR-0008)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from tests.conftest import run_check

from rn_forge.kiln import checks
from rn_forge.kiln.devops.notes import stamp_unreleased
from rn_forge.kiln.modules.docs.checks import site, structure
from rn_forge.kiln.modules.docs.mkdocs import read_mkdocs
from rn_forge.kiln.modules.docs.packages import check_packages
from rn_forge.kiln.modules.docs.pages import nav_pages
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

PKG = "packages/alpha"
TABLE = '\n[archetype.python-lib]\npackages = ["packages/alpha"]\n'
MKDOCS = "site_name: alpha\nnav:\n  - Home: index.md\n  - Changelog: changelog.md\n"
URLS = "\n".join(
    f'{key} = "https://example.org/{key}"'
    for key in ("Documentation", "Source", "Changelog", "Issues")
)
GOOD = {
    f"{PKG}/mkdocs.yml": MKDOCS,
    f"{PKG}/docs/index.md": "# Alpha\n",
    f"{PKG}/docs/guides/usage.md": "# Usage\n",
    f"{PKG}/docs/changelog.md": f'--8<-- "{PKG}/CHANGELOG.md"\n',
    f"{PKG}/CHANGELOG.md": (
        "# Changelog\n\n## [Unreleased]\n\n## [0.1.0] - 2026-09-26\n"
    ),
    f"{PKG}/pyproject.toml": f"[project]\nname = 'alpha'\n[project.urls]\n{URLS}\n",
    f"{PKG}/README.md": "# alpha\n\n[docs](https://example.org/docs)\n",
    "pyproject.toml": f"[tool.uv.workspace]\nmembers = ['{PKG}']\n",
}


def _lib(repo, **overrides: str | None) -> Path:
    files = {**GOOD, **overrides}
    root = repo(
        archetype=ArchetypeName.PYTHON_LIB,
        **{k.replace("/", "__"): v for k, v in files.items() if v is not None},
    )
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(config.read_text(encoding="utf-8") + TABLE, encoding="utf-8")
    return root


def _codes(root: Path) -> list[str]:
    return [f.code for f in check_packages(root, load_config(root))]


def test_a_well_formed_package_reports_nothing(repo) -> None:
    assert _codes(_lib(repo)) == []


def test_a_stamped_changelog_passes_the_check(repo) -> None:
    stamped = stamp_unreleased(
        "# Changelog\n\n## [Unreleased]\n\n- x\n\n## [0.1.0] - 2026-09-26\n",
        "0.2.0",
        "2026-12-10",
    )
    root = _lib(repo, **{f"{PKG}/CHANGELOG.md": stamped})
    assert _codes(root) == []


CASES = {
    "docs.package-missing-mkdocs": {f"{PKG}/mkdocs.yml": None},
    "docs.package-missing-index": {f"{PKG}/docs/index.md": None},
    "docs.package-missing-guides": {f"{PKG}/docs/guides/usage.md": None},
    "docs.kebab-case": {f"{PKG}/docs/guides/Bad_Name.md": "# Bad\n"},
    "docs.package-governance-area": {f"{PKG}/docs/adr/index.md": "# ADR\n"},
    "docs.package-changelog": {
        f"{PKG}/CHANGELOG.md": "# Changelog\n\n## [Unreleased]\n\n## 0.1.0\n"
    },
    "docs.package-changelog-page": {f"{PKG}/docs/changelog.md": "# Changelog\n"},
    "docs.package-urls": {
        f"{PKG}/pyproject.toml": "[project]\nname = 'alpha'\n[project.urls]\n"
        + URLS.replace('"https://example.org/Source"', '"http://example.org"')
    },
    "docs.package-readme-relative-link": {
        f"{PKG}/README.md": "# alpha\n\n[docs](docs/index.md)\n"
    },
    "docs.package-unlisted": {
        "pyproject.toml": "[tool.uv.workspace]\nmembers = ['packages/*']\n",
        "packages/stray/pyproject.toml": "[project]\nname = 'stray'\n",
    },
}


@pytest.mark.parametrize("code", CASES)
def test_each_code_has_a_fixture_reporting_only_it(repo, code: str) -> None:
    root = _lib(repo, **CASES[code])
    assert _codes(root) == [code]


def test_docs_structure_runs_the_package_checks(repo) -> None:
    root = _lib(repo, **CASES["docs.package-missing-index"])
    found = [f.code for f in run_check(structure.NAME, root)]
    assert "docs.package-missing-index" in found


def test_changelog_nav_must_name_the_page(repo) -> None:
    root = _lib(
        repo, **{f"{PKG}/mkdocs.yml": "site_name: alpha\nnav:\n  - Home: index.md\n"}
    )
    assert _codes(root) == ["docs.package-changelog-page"]


def test_a_changelog_needs_an_unreleased_heading(repo) -> None:
    root = _lib(
        repo, **{f"{PKG}/CHANGELOG.md": "# Changelog\n\n## [0.1.0] - 2026-09-26\n"}
    )
    assert _codes(root) == ["docs.package-changelog"]


def test_a_generated_reference_is_not_naming_checked(repo) -> None:
    root = _lib(repo, **{f"{PKG}/docs/reference/Odd_Name.md": "# Odd\n"})
    assert _codes(root) == []


def test_the_rendered_python_lib_reports_none(
    rendered: Callable[[str], Path],
) -> None:
    root = rendered(ArchetypeName.PYTHON_LIB)
    assert check_packages(root, load_config(root)) == []


def test_an_app_package_with_docs_is_not_allowed(repo) -> None:
    root = repo(
        archetype=ArchetypeName.PYTHON_APP,
        **{
            "pyproject.toml": "[tool.uv.workspace]\nmembers = ['packages/*']\n",
            "packages__core__docs__index.md".replace("__", "/"): "# Core\n",
        },
    )
    findings = check_packages(root, load_config(root))
    assert [f.code for f in findings] == ["docs.package-docs-not-allowed"]
    assert findings[0].message == (
        "package docs sites are python-lib only (kiln ADR-0008); "
        "document packages/core in the root site"
    )


def test_an_app_package_without_docs_is_fine(repo) -> None:
    root = repo(
        archetype=ArchetypeName.PYTHON_APP,
        **{
            "pyproject.toml": "[tool.uv.workspace]\nmembers = ['packages/*']\n",
            "packages/core/pyproject.toml": "[project]\nname = 'core'\n",
        },
    )
    assert check_packages(root, load_config(root)) == []


def test_mkdocs_tags_do_not_stop_the_read(tmp_path: Path) -> None:
    path = tmp_path / "mkdocs.yml"
    path.write_text(
        "site_name: x\n"
        "a: !!python/name:x.y\n"
        "b: !!python/object/apply:x.y [1]\n"
        "c: !ENV [HOME, d]\n"
        "e: !relative $config_dir\n"
        "nav:\n  - Home: index.md\n",
        encoding="utf-8",
    )
    config = read_mkdocs(path)
    assert list(config) == ["site_name", "a", "b", "c", "e", "nav"]
    assert config["nav"] == [{"Home": "index.md"}]


def test_docs_site_runs_on_a_tagged_mkdocs(repo) -> None:
    root = _lib(
        repo,
        **{
            "mkdocs.yml": "site_name: root\nnav:\n  - Home: index.md\n"
            "markdown_extensions:\n  - pymdownx.superfences:\n"
            "      custom_fences:\n        - name: m\n"
            "          format: !!python/name:pymdownx.superfences.fence_code_format\n",
            "docs/index.md": "# Root\n",
        },
    )
    run_check(site.NAME, root)


def test_a_tagged_scalar_in_the_nav_is_not_a_page(tmp_path: Path) -> None:
    path = tmp_path / "mkdocs.yml"
    path.write_text(
        "nav:\n  - Home: index.md\n  - Tagged: !ENV PAGE\n"
        "  - Name: !!python/name:x.y\n",
        encoding="utf-8",
    )
    nav = read_mkdocs(path)["nav"]
    assert not isinstance(nav[1]["Tagged"], str)
    assert not isinstance(nav[2]["Name"], str)
    assert "PAGE" not in nav_pages(nav)
    assert "index.md" in nav_pages(nav)


def test_checker_agrees(repo) -> None:
    root = _lib(
        repo,
        **{
            "docs/_areas.yml": (
                "version: 1\nareas:\n  - key: guides\n    title: Guides\n"
                "    nav: children\n"
            )
        },
    )
    assert "docs.packages-area-missing" not in _codes(root)
    assert _codes(root) == []
