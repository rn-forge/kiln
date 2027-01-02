"""The root tool groups the enabled modules contribute."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
from tests.conftest import write_config

from rn_forge.kiln.modules.cicd.config import CICD_TOOLS
from rn_forge.kiln.modules.core import CORE
from rn_forge.kiln.modules.core.tooling import CORE_TOOLS, distribution
from rn_forge.kiln.composition.tooling import root_groups, write_root
from rn_forge.kiln.modules.core.versions import PYTHON_VERSION
from rn_forge.kiln.modules.cicd import CICD
from rn_forge.kiln.modules.docs import DOCS
from rn_forge.kiln.modules.instructions import InstructionsModule
from rn_forge.kiln.modules.node import NODE
from rn_forge.kiln.modules.python import PYTHON
from rn_forge.kiln.modules.python.pyproject import PYTHON_TOOLS
from rn_forge.kiln.modules.tasks import TASKS
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

INSTRUCTIONS = InstructionsModule(TASKS.public_tasks)

DEV = [
    "actionlint-py>=1.7",
    "google-yamlfmt>=0.21.0",
    "import-linter>=2.15",
    "pip-audit>=2.10",
    "pip-licenses>=5",
    "pyright>=1.1",
    "pytest>=9.1",
    "pytest-cov>=7.1",
    "pytest-xdist>=3.8",
    "ruff>=0.16",
    "taplo>=0.9",
    "zizmor>=1.31",
]
DEV_LIB = sorted([*DEV, "coverage[toml]>=7.6"], key=distribution)
DOCS_NONE = [
    "mdformat>=1.0.0",
    "mdformat-front-matters>=2.0.0",
    "mdformat-gfm>=0.4",
    "mdformat-mkdocs>=5.3.0",
]
DOCS_NO_PACKAGE = [*DOCS_NONE, "mkdocs-material>=9.6"]
DOCS_MKDOCS = [*DOCS_NONE, "mkdocs-material>=9.6", "mkdocstrings[python]>=0.30"]
DOCS_MKDOCS_LIB = [
    *DOCS_NONE,
    "mkdocs-material>=9.6",
    "mkdocs-monorepo-plugin>=1.1",
    "mkdocstrings[python]>=0.30",
]

ARCHETYPES = [
    (ArchetypeName.PYTHON_APP, {}),
    (ArchetypeName.PYTHON_TOOL, {}),
    (ArchetypeName.PYTHON_LIB, {"packages": ["packages/a"]}),
    (ArchetypeName.PYTHON_WEB_API, {"backend": "fastapi"}),
    (ArchetypeName.PYTHON_WEB_APP, {"backend": "fastapi", "frontend": "angular"}),
    (ArchetypeName.NODE_LIB, {}),
    (ArchetypeName.DOCS_SITE, {"sonar": False}),
]


def _expected(archetype: str) -> dict[str, list[str]]:
    lib = archetype == ArchetypeName.PYTHON_LIB
    if archetype in (ArchetypeName.NODE_LIB, ArchetypeName.DOCS_SITE):
        dev = sorted([*CORE_TOOLS, *CICD_TOOLS], key=distribution)
        return {"dev": dev, "docs": DOCS_NO_PACKAGE}
    group = DOCS_MKDOCS_LIB if lib else DOCS_MKDOCS
    return {"dev": DEV_LIB if lib else DEV, "docs": group}


@pytest.mark.parametrize(("archetype", "extra"), ARCHETYPES)
def test_root_groups_match_todays_lists(
    tmp_path: Path, archetype: str, extra: dict[str, object]
) -> None:
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    config = load_config(tmp_path)
    assert root_groups(config) == _expected(archetype)


def test_each_module_contributes_only_its_tools(tmp_path: Path) -> None:
    write_config(
        tmp_path, ArchetypeName.PYTHON_LIB, name="demo", packages=["packages/a"]
    )
    config = load_config(tmp_path)
    assert CORE.tool_dependencies(config) == {
        "dev": ["google-yamlfmt>=0.21.0", "taplo>=0.9"]
    }
    assert CICD.tool_dependencies(config) == {
        "dev": ["actionlint-py>=1.7", "zizmor>=1.31"]
    }
    assert PYTHON.tool_dependencies(config) == {
        "dev": [
            "import-linter>=2.15",
            "pip-audit>=2.10",
            "pip-licenses>=5",
            "pyright>=1.1",
            "pytest>=9.1",
            "pytest-cov>=7.1",
            "pytest-xdist>=3.8",
            "ruff>=0.16",
            "coverage[toml]>=7.6",
        ]
    }
    assert DOCS.tool_dependencies(config) == {
        "docs": [
            "mdformat>=1.0.0",
            "mdformat-front-matters>=2.0.0",
            "mdformat-gfm>=0.4",
            "mdformat-mkdocs>=5.3.0",
            "mkdocs-material>=9.6",
            "mkdocs-monorepo-plugin>=1.1",
            "mkdocstrings[python]>=0.30",
        ]
    }
    for module in (NODE, TASKS, INSTRUCTIONS):
        assert module.tool_dependencies(config) == {}


def test_no_entry_is_listed_twice(tmp_path: Path) -> None:
    write_config(tmp_path, ArchetypeName.PYTHON_APP, name="demo")
    config = load_config(tmp_path)
    entries = [
        entry
        for module in (CORE, PYTHON, NODE, DOCS, TASKS, CICD, INSTRUCTIONS)
        for entry in module.tool_dependencies(config).get("dev", [])
    ]
    assert len(entries) == len(set(entries))


def test_every_dev_entry_has_a_floor() -> None:
    tools = [*CORE_TOOLS, *CICD_TOOLS, *PYTHON_TOOLS]
    assert tools
    for entry in tools:
        assert re.match(r"^[A-Za-z0-9_.\[\]-]+>=\d", entry), entry


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def test_floors_match_the_lock() -> None:
    lock = tomllib.loads(
        (Path(__file__).parents[2] / "uv.lock").read_text(encoding="utf-8")
    )
    locked = {package["name"]: package["version"] for package in lock["package"]}
    for entry in [*CORE_TOOLS, *CICD_TOOLS, *PYTHON_TOOLS]:
        name, floor = entry.split(">=")
        assert _version_key(floor) <= _version_key(locked[name]), entry


TASK_TOOLS = {
    distribution(entry) for entry in [*CORE_TOOLS, *CICD_TOOLS, *PYTHON_TOOLS]
} - {"pytest-xdist"}


def test_dev_group_names_pytest_xdist() -> None:
    assert any(e.startswith("pytest-xdist>=") for e in PYTHON_TOOLS)


def test_pytest_xdist_is_not_a_task_tool() -> None:
    assert "pytest-xdist" not in TASK_TOOLS


def test_pip_licenses_is_a_task_tool() -> None:
    assert "pip-licenses" in TASK_TOOLS
    assert any(e.startswith("pip-licenses") for e in PYTHON_TOOLS)


def test_the_formatter_is_a_dev_dependency_and_a_task_tool() -> None:
    assert "google-yamlfmt" in TASK_TOOLS
    assert len([e for e in CORE_TOOLS if e.startswith("google-yamlfmt>=")]) == 1


TOOLING_ARCHETYPES = [
    (ArchetypeName.DOCS_SITE, {"sonar": False}),
    (ArchetypeName.NODE_LIB, {}),
]


@pytest.mark.parametrize(("archetype", "extra"), TOOLING_ARCHETYPES)
def test_write_root_writes_the_tooling_root(
    tmp_path: Path, archetype: str, extra: dict[str, object]
) -> None:
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    config = load_config(tmp_path)
    write_root(tmp_path, config)
    document = tomllib.loads((tmp_path / "pyproject.toml").read_text(encoding="utf-8"))
    groups = root_groups(config)
    assert document["tool"] == {"uv": {"no-sources": True}}
    assert document["dependency-groups"] == {
        "dev": groups["dev"],
        "docs": groups["docs"],
    }
    assert "project" not in document
    assert (tmp_path / ".python-version").read_text(
        encoding="utf-8"
    ) == f"{PYTHON_VERSION}\n"
    assert "## uv ##\n" in (tmp_path / ".gitignore").read_text(encoding="utf-8")


@pytest.mark.parametrize(("archetype", "extra"), TOOLING_ARCHETYPES)
def test_a_tooling_root_has_no_python_tools(
    tmp_path: Path, archetype: str, extra: dict[str, object]
) -> None:
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    names = {
        distribution(entry)
        for entries in root_groups(load_config(tmp_path)).values()
        for entry in entries
    }
    assert not names & {
        "ruff",
        "pyright",
        "pytest",
        "import-linter",
        "pip-audit",
        "pip-licenses",
    }
