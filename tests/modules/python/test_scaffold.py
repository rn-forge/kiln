"""`uv init` + reconcile, and the scaffold completes `pyproject.toml`.

`uv` is invoked once, into an empty directory, and the reconcile leaves a
`pyproject.toml` with the settings the scaffold fixes, without kiln ever writing the file
kiln apply owns nothing of (kiln ADR-0003, ADR-0005). The scaffold also adds the
rn-forge dependency lines and the `docs` group so `rn-forge-deps` and
`task setup` pass on a fresh `kiln new` repo too.
"""

from __future__ import annotations

from rn_forge.kiln.config import (
    members,
    for_config,
    pyproject_paths,
)

import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from tests.conftest import write_config
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.core import CORE
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.core.tooling import distribution
from rn_forge.kiln.composition.tooling import root_groups
from rn_forge.kiln.modules.python import pyproject as python_pyproject
from rn_forge.kiln.modules.python import scaffold as python_scaffold
from rn_forge.kiln.modules.python.checks import rn_forge_deps
from rn_forge.kiln.modules.core.gitignore import uv_gitignore
from rn_forge.kiln.modules.python.pyproject import (
    PYRIGHT_EXPECTED,
    PYTEST_ADDOPTS,
    REQUIRES_PYTHON,
)
from rn_forge.kiln.modules.python.scaffold import (
    add_package,
    reconcile_backend,
    scaffold_backend,
)
from rn_forge.kiln.modules.python.uv_init import SAMPLE_TEST, sample_test
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.composition.tooling import root_groups

TAPLO = Path(sys.executable).parent / "taplo"


def scaffold(root: Path, config: KilnConfig) -> None:
    """`uv init` into *root*, then reconcile it where it was written."""
    raw = root.parent / f"{root.name}-raw"
    raw.mkdir()
    scaffold_backend(raw, config)
    reconcile_backend(raw, root, config, root_groups(config))


def _root(tmp_path: Path, archetype: str) -> Path:
    is_lib = archetype == ArchetypeName.PYTHON_LIB
    return write_config(
        tmp_path,
        archetype,
        name="demo-lib" if is_lib else "demo-tool",
        packages=["packages/demo-alpha", "packages/demo-beta"] if is_lib else None,
    )


def _mismatches(config: KilnConfig, root: Path) -> list[str]:
    """Each scaffold-fixed pyproject setting that a `pyproject.toml` lacks."""
    found: list[str] = []
    for relative in pyproject_paths(config):
        path = root / relative
        if not path.exists():
            continue
        document = tomllib.loads(path.read_text(encoding="utf-8"))
        tool = document.get("tool", {})
        for key, expected in PYRIGHT_EXPECTED.items():
            if tool.get("pyright", {}).get(key) != expected:
                found.append(f"{relative}: tool.pyright.{key}")
        addopts = tool.get("pytest", {}).get("ini_options", {}).get("addopts")
        if addopts != PYTEST_ADDOPTS:
            found.append(f"{relative}: tool.pytest.ini_options.addopts")
    return found


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL]
)
def test_scaffold_then_reconcile_passes_check_8a(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    config = load_config(root)
    scaffold(root, config)
    assert (root / "pyproject.toml").is_file()
    assert (root / "src" / "demo_tool" / "__init__.py").is_file()
    assert _mismatches(config, root) == []


def test_scaffold_a_workspace_passes_check_8a_at_root_and_members(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_LIB)
    config = load_config(root)
    scaffold(root, config)
    assert (root / "pyproject.toml").is_file()
    assert (root / "packages" / "demo-alpha" / "pyproject.toml").is_file()
    assert (root / "packages" / "demo-beta" / "pyproject.toml").is_file()
    assert _mismatches(config, root) == []


def test_scaffold_never_leaves_a_git_tree_or_a_readme(tmp_path: Path) -> None:
    """Scaffolding shells out to `uv init` alone; it never templates its output (D16)."""
    root = _root(tmp_path, ArchetypeName.PYTHON_APP)
    config = load_config(root)
    scaffold(root, config)
    assert not (root / ".git").exists()
    assert not (root / "README.md").exists()


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB],
)
def test_rn_forge_deps_passes_after_scaffold(tmp_path: Path, archetype: str) -> None:
    root = _root(tmp_path, archetype)
    config = load_config(root)
    scaffold(root, config)
    assert rn_forge_deps.check(config, root) == []


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL]
)
def test_root_dependencies_match_archetype_order(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    config = load_config(root)
    scaffold(root, config)
    document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    required = for_config(config).dependencies.required
    assert document["project"]["dependencies"] == [
        archetypes.requirement(name) for name in required
    ]


@pytest.mark.parametrize(
    "archetype",
    [
        ArchetypeName.PYTHON_TOOL,
        ArchetypeName.PYTHON_APP,
        ArchetypeName.PYTHON_WEB_API,
        ArchetypeName.PYTHON_WEB_APP,
    ],
)
def test_no_root_declares_an_index(tmp_path: Path, archetype: str) -> None:
    root = _root(tmp_path, archetype)
    if archetype.startswith("python-web"):
        config = root / ".rn-forge" / "kiln" / "config.toml"
        config.write_text(
            config.read_text(encoding="utf-8")
            + f'\n[archetype."{archetype}"]\nbackend = "fastapi"\n',
            encoding="utf-8",
        )
    config = load_config(root)
    scaffold(root, config)
    document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert "index" not in document["tool"]["uv"]


def test_workspace_members_carry_dependencies_root_does_not(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_LIB)
    config = load_config(root)
    scaffold(root, config)
    required = for_config(config).dependencies.required
    expected = [archetypes.requirement(name) for name in required]
    for package in ("demo-alpha", "demo-beta"):
        member = tomllib.loads(
            (root / "packages" / package / "pyproject.toml").read_text(encoding="utf-8")
        )
        assert member["project"]["dependencies"] == expected
    root_document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert "project" not in root_document


def test_root_docs_group_carries_the_mkdocs_entries(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_TOOL)
    config = load_config(root)
    scaffold(root, config)
    document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    docs_group = document["dependency-groups"]["docs"]
    assert "mdformat>=1.0.0" in docs_group
    has_mkdocs_entry = any(entry.startswith("mkdocs-") for entry in docs_group)
    assert has_mkdocs_entry


def test_check_8a_still_passes(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_TOOL)
    config = load_config(root)
    scaffold(root, config)
    assert _mismatches(config, root) == []


UV_FIXTURE = (
    Path(__file__).resolve().parents[2] / "fixtures" / "scaffold" / "uv" / ".gitignore"
)


def test_live_uv_capture_matches_the_fixture() -> None:
    assert uv_gitignore() == UV_FIXTURE.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB]
)
def test_scaffold_seeds_the_uv_body_once_at_the_root(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    assert (root / ".gitignore").read_text(encoding="utf-8") == (
        "## uv ##\n" + UV_FIXTURE.read_text(encoding="utf-8")
    )
    scaffolded = [
        p.relative_to(root)
        for p in root.rglob("*")
        if ".uv-cache" not in p.relative_to(root).parts  # `task`'s UV_CACHE_DIR
    ]
    assert [p for p in scaffolded if p.name == ".gitignore"] == [Path(".gitignore")]
    assert [p for p in scaffolded if p.name == ".git"] == []


@pytest.mark.parametrize(
    ("archetype", "relative"),
    [
        (ArchetypeName.PYTHON_TOOL, "pyproject.toml"),
        (ArchetypeName.PYTHON_LIB, "pyproject.toml"),
        (ArchetypeName.PYTHON_LIB, "packages/demo-alpha/pyproject.toml"),
    ],
)
def test_dependency_lists_are_multiline_and_tables_spaced(
    tmp_path: Path, archetype: str, relative: str
) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    text = (root / relative).read_text(encoding="utf-8")
    document = tomllib.loads(text)
    lists = {
        key: value
        for key, value in [
            ("dependencies", document.get("project", {}).get("dependencies", [])),
            *document.get("dependency-groups", {}).items(),
        ]
        if value
    }
    assert lists
    for key, values in lists.items():
        assert f"{key} = [\n" in text, key
        for value in values:
            assert f'    "{value}",\n' in text, value
    assert re.search(r"[^\n]\n\[", text) is None  # every table follows a blank line


_TAPLO_CELLS = [
    (ArchetypeName.PYTHON_TOOL, "pyproject.toml"),
    (ArchetypeName.PYTHON_LIB, "pyproject.toml"),
    (ArchetypeName.PYTHON_LIB, "packages/demo-alpha/pyproject.toml"),
]


@pytest.mark.parametrize(("archetype", "relative"), _TAPLO_CELLS)
def test_dev_group_has_taplo(tmp_path: Path, archetype: str, relative: str) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    groups = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
        "dependency-groups"
    ]
    assert "taplo" in [distribution(e) for e in groups["dev"]]


@pytest.mark.parametrize(("archetype", "relative"), _TAPLO_CELLS)
def test_dev_group_has_zizmor_and_actionlint(
    tmp_path: Path, archetype: str, relative: str
) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    groups = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
        "dependency-groups"
    ]
    assert "zizmor" in [distribution(e) for e in groups["dev"]]
    assert "actionlint-py" in [distribution(e) for e in groups["dev"]]


@pytest.mark.parametrize(("archetype", "relative"), _TAPLO_CELLS)
def test_dev_group_has_pip_audit(tmp_path: Path, archetype: str, relative: str) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    groups = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
        "dependency-groups"
    ]
    assert "pip-audit" in [distribution(e) for e in groups["dev"]]


@pytest.mark.parametrize(("archetype", "relative"), _TAPLO_CELLS)
def test_no_kiln_in_dev_group(tmp_path: Path, archetype: str, relative: str) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    groups = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
        "dependency-groups"
    ]
    assert not [r for g in groups.values() for r in g if "rn-forge-kiln" in r]


@pytest.mark.parametrize(("archetype", "relative"), _TAPLO_CELLS)
def test_reconciled_pyproject_is_taplo_clean(
    tmp_path: Path, archetype: str, relative: str
) -> None:
    root = _root(tmp_path, archetype)
    config = load_config(root)
    scaffold(root, config)
    (taplo,) = (a for a in CORE.artifacts(config, root) if a.path == ".taplo.toml")
    (root / ".taplo.toml").write_text(taplo.content, encoding="utf-8")
    result = subprocess.run(
        [str(TAPLO), "fmt", "--check", "--diff", relative],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_readable_toml_round_trips_and_keeps_comments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    root = _root(tmp_path / "config", ArchetypeName.PYTHON_LIB)
    config = load_config(root)
    scaffold_backend(raw, config)
    member = raw / "packages" / "demo-alpha" / "pyproject.toml"
    member.write_text("# kept: a repo comment\n" + member.read_text("utf-8"), "utf-8")

    readable = tmp_path / "readable"
    reconcile_backend(raw, readable, config, root_groups(config))
    monkeypatch.setattr(python_pyproject, "_multiline_lists", lambda path: None)
    dense = tmp_path / "dense"
    reconcile_backend(raw, dense, config, root_groups(config))

    for relative in ("pyproject.toml", "packages/demo-alpha/pyproject.toml"):
        pretty = (readable / relative).read_text(encoding="utf-8")
        plain = (dense / relative).read_text(encoding="utf-8")
        assert pretty != plain
        assert tomllib.loads(pretty) == tomllib.loads(plain)
    member_text = (readable / "packages/demo-alpha/pyproject.toml").read_text("utf-8")
    assert member_text.startswith("# kept: a repo comment\n")


def test_apply_does_not_reformat_repo_owned_toml(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_TOOL)
    scaffold(root, load_config(root))
    pyproject = root / "pyproject.toml"
    dense = pyproject.read_text(encoding="utf-8") + '\n[tool.demo]\nx = ["a", "b"]\n'
    pyproject.write_text(dense, encoding="utf-8")

    cycle.apply(root)
    assert pyproject.read_text(encoding="utf-8") == dense


@pytest.mark.parametrize(
    ("archetype", "packages"),
    [
        (ArchetypeName.PYTHON_APP, {".": "demo-tool"}),
        (ArchetypeName.PYTHON_TOOL, {".": "demo-tool"}),
        (
            ArchetypeName.PYTHON_LIB,
            {"packages/demo-alpha": "demo-alpha", "packages/demo-beta": "demo-beta"},
        ),
    ],
)
def test_scaffold_writes_a_sample_test_into_each_package(
    tmp_path: Path, archetype: str, packages: dict[str, str]
) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    written = {
        p.relative_to(root)
        for p in root.rglob("test_*.py")
        if ".uv-cache" not in p.relative_to(root).parts
    }
    assert written == {Path(package) / SAMPLE_TEST for package in packages}
    for package, name in packages.items():
        body = (root / package / SAMPLE_TEST).read_text(encoding="utf-8")
        assert body == sample_test(name)


def test_sample_test_fits_at_a_long_name() -> None:
    name = "-".join(["abcdefgh"] * 6) + "xyz"
    assert len(name) == 56
    module = name.replace("-", "_")
    body = sample_test(name)
    assert max(len(line) for line in body.splitlines()) <= 88
    assert body == (
        f"import {module}\n\n\n"
        "def test_package_imports():\n"
        f"    assert {module}.__spec__ is not None\n"
    )


def _bare_lib(tmp_path: Path) -> Path:
    return write_config(tmp_path, ArchetypeName.PYTHON_LIB, name="demo-lib")


def test_a_python_lib_with_no_packages_is_a_bare_workspace(
    tmp_path: Path,
) -> None:
    root = _bare_lib(tmp_path)
    scaffold(root, load_config(root))
    document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert document["tool"]["uv"]["workspace"] == {"members": []}
    assert not (root / "packages").exists()


@pytest.mark.parametrize(
    ("archetype", "expected"),
    [(ArchetypeName.PYTHON_LIB, True), (ArchetypeName.PYTHON_TOOL, False)],
)
def test_only_python_lib_gets_the_monorepo_plugin(
    tmp_path: Path, archetype: str, expected: bool
) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert ("mkdocs-monorepo-plugin>=1.1" in document["dependency-groups"]["docs"]) == (
        expected
    )


def test_the_python_lib_docs_group_is_pinned(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_LIB)
    scaffold(root, load_config(root))
    rendered = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert rendered["dependency-groups"]["docs"] == [
        "mdformat>=1.0.0",
        "mdformat-front-matters>=2.0.0",
        "mdformat-gfm>=0.4",
        "mdformat-mkdocs>=5.3.0",
        "mkdocs-material>=9.6",
        "mkdocs-monorepo-plugin>=1.1",
        "mkdocstrings[python]>=0.30",
    ]


@pytest.mark.parametrize(
    ("archetype", "scripts"),
    [
        (ArchetypeName.PYTHON_TOOL, {"demo-tool": "demo_tool.main:app"}),
        (ArchetypeName.PYTHON_APP, {"demo-tool": "demo_tool.main:app"}),
        (ArchetypeName.PYTHON_LIB, None),
    ],
)
def test_scaffold_points_project_scripts_at_the_app(
    tmp_path: Path, archetype: str, scripts: dict[str, str] | None
) -> None:
    root = _root(tmp_path, archetype)
    scaffold(root, load_config(root))
    document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert document.get("project", {}).get("scripts") == scripts


WEB_API_CONFIG = """
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "python-web-api"

[archetype."python-web-api"]
backend = "fastapi"
"""


def _web_api(tmp_path: Path) -> Path:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(WEB_API_CONFIG, encoding="utf-8")
    return tmp_path


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _scaffolded(tmp_path: Path, archetype: str) -> tuple[Path, KilnConfig]:
    root = (
        _web_api(tmp_path)
        if archetype == ArchetypeName.PYTHON_WEB_API
        else _root(tmp_path, archetype)
    )
    config = load_config(root)
    scaffold(root, config)
    return root, config


def _add_package(root: Path, config: KilnConfig, name: str) -> Path:
    add_package(root, config, name, "acme", "demo-lib", root_groups(config))
    return root / "packages" / name


def test_readme_is_set_where_a_readme_is_seeded(tmp_path: Path) -> None:
    app, _ = _scaffolded(tmp_path / "app", ArchetypeName.PYTHON_APP)
    lib, _ = _scaffolded(tmp_path / "lib", ArchetypeName.PYTHON_LIB)
    api, _ = _scaffolded(tmp_path / "api", ArchetypeName.PYTHON_WEB_API)

    assert _toml(app / "pyproject.toml")["project"]["readme"] == "README.md"
    for member in ("demo-alpha", "demo-beta"):
        document = _toml(lib / "packages" / member / "pyproject.toml")
        assert document["project"]["readme"] == "README.md"
    assert "project" not in _toml(lib / "pyproject.toml")
    (member_pyproject,) = (api / "pyproject.toml").parent.glob("*/*/pyproject.toml")
    assert "readme" not in _toml(member_pyproject)["project"]


def test_every_package_is_typed(tmp_path: Path) -> None:
    app, _ = _scaffolded(tmp_path / "app", ArchetypeName.PYTHON_APP)
    lib, _ = _scaffolded(tmp_path / "lib", ArchetypeName.PYTHON_LIB)
    api, api_config = _scaffolded(tmp_path / "api", ArchetypeName.PYTHON_WEB_API)

    assert (app / "src" / "demo_tool" / "py.typed").is_file()
    assert (
        lib / "packages" / "demo-alpha" / "src" / "demo_alpha" / "py.typed"
    ).is_file()
    (api_dir,) = members(api_config)
    assert (api / api_dir / "src" / "demo_api" / "py.typed").is_file()


def test_lib_members_are_libraries(tmp_path: Path) -> None:
    root, config = _scaffolded(tmp_path, ArchetypeName.PYTHON_LIB)
    added = _add_package(root, config, "demo-gamma")

    for member, module in (
        (root / "packages" / "demo-alpha", "demo_alpha"),
        (added, "demo_gamma"),
    ):
        assert "scripts" not in _toml(member / "pyproject.toml")["project"]
        init = (member / "src" / module / "__init__.py").read_text(encoding="utf-8")
        assert "def main" not in init


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_WEB_API],
)
def test_app_package_keeps_no_uv_init_stub(tmp_path: Path, archetype: str) -> None:
    root, _ = _scaffolded(tmp_path, archetype)

    inits = [
        p
        for p in root.glob("**/src/*/__init__.py")
        if ".venv" not in p.parts and ".staging" not in p.parts
    ]
    assert inits
    for init in inits:
        text = init.read_text(encoding="utf-8")
        assert "def main" not in text
        assert "print(" not in text


def test_console_script_still_points_at_main_app(tmp_path: Path) -> None:
    app, _ = _scaffolded(tmp_path, ArchetypeName.PYTHON_APP)
    scripts = _toml(app / "pyproject.toml")["project"]["scripts"]
    assert list(scripts.values()) == ["demo_tool.main:app"]


def test_python_version_sits_at_the_workspace_root(tmp_path: Path) -> None:
    app, _ = _scaffolded(tmp_path / "app", ArchetypeName.PYTHON_APP)
    lib, lib_config = _scaffolded(tmp_path / "lib", ArchetypeName.PYTHON_LIB)
    api, _ = _scaffolded(tmp_path / "api", ArchetypeName.PYTHON_WEB_API)
    added = _add_package(lib, lib_config, "demo-gamma")

    assert (app / ".python-version").is_file()
    assert (lib / ".python-version").is_file()
    assert (api / ".python-version").is_file()
    assert sorted(p.relative_to(lib) for p in lib.rglob(".python-version")) == [
        Path(".python-version")
    ]
    assert not (added / ".python-version").exists()
    assert sorted(p.relative_to(api) for p in api.rglob(".python-version")) == [
        Path(".python-version")
    ]


def test_lib_root_points_tools_at_packages(tmp_path: Path) -> None:
    lib, _ = _scaffolded(tmp_path / "lib", ArchetypeName.PYTHON_LIB)
    app, _ = _scaffolded(tmp_path / "app", ArchetypeName.PYTHON_APP)

    document = _toml(lib / "pyproject.toml")
    assert document["tool"]["pyright"]["include"] == ["packages"]
    assert document["tool"]["pytest"]["ini_options"]["testpaths"] == ["packages"]
    assert "coverage[toml]>=7.6" in document["dependency-groups"]["dev"]

    other = _toml(app / "pyproject.toml")
    assert "include" not in other["tool"]["pyright"]
    assert "testpaths" not in other["tool"]["pytest"]["ini_options"]
    assert "coverage[toml]>=7.6" not in other["dependency-groups"]["dev"]


def _uv(path: Path) -> dict[str, Any]:
    return _toml(path).get("tool", {}).get("uv", {})


def _scaffolded_tool(tmp_path: Path) -> Path:
    write_config(tmp_path, ArchetypeName.PYTHON_TOOL, name="demo-tool")
    scaffold(tmp_path, load_config(tmp_path))
    return tmp_path


@pytest.mark.parametrize(
    "kind", [ArchetypeName.PYTHON_APP, "lifecycle", ArchetypeName.PYTHON_WEB_API]
)
def test_application_roots_ignore_sources(tmp_path: Path, kind: str) -> None:
    if kind == "lifecycle":
        root = _scaffolded_tool(tmp_path)
    else:
        root, _ = _scaffolded(tmp_path, kind)

    assert _uv(root / "pyproject.toml")["no-sources"] is True


def test_members_do_not_set_it(tmp_path: Path) -> None:
    root, config = _scaffolded(tmp_path, ArchetypeName.PYTHON_WEB_API)

    (member,) = members(config)
    assert "no-sources" not in _uv(root / member / "pyproject.toml")


def test_python_lib_keeps_sources(tmp_path: Path) -> None:
    root, _ = _scaffolded(tmp_path, ArchetypeName.PYTHON_LIB)

    for path in root.rglob("pyproject.toml"):
        assert "no-sources" not in _uv(path)


def test_build_backend_survives(tmp_path: Path) -> None:
    root, _ = _scaffolded(tmp_path, ArchetypeName.PYTHON_APP)

    uv = _uv(root / "pyproject.toml")
    assert "build-backend" in uv
    assert uv["no-sources"] is True


def test_addopts_runs_on_every_core() -> None:
    tokens = PYTEST_ADDOPTS.split()
    assert tokens[tokens.index("-n") + 1] == "auto"


def test_a_test_run_lists_its_slowest_tests(tmp_path: Path) -> None:
    (tmp_path / "pytest.ini").write_text(
        f"[pytest]\naddopts = {PYTEST_ADDOPTS}\n", encoding="utf-8"
    )
    (tmp_path / "test_x.py").write_text(
        "import time\n\n\n"
        "def test_quick() -> None:\n    pass\n\n\n"
        "def test_sleeps() -> None:\n    time.sleep(1.2)\n",
        encoding="utf-8",
    )
    env = {
        key: value
        for key, value in os.environ.items()
        if key != "PYTEST_ADDOPTS" and not key.startswith("PYTEST_XDIST")
    }

    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--basetemp",
            str(tmp_path / "t"),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert run.returncode == 0, run.stdout + run.stderr
    _, heading, slowest = run.stdout.partition("slowest 10 durations")
    assert heading, run.stdout
    assert "test_sleeps" in slowest
    assert "test_quick" not in slowest


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB],
)
def test_a_scaffolded_root_writes_the_merged_groups(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    config = load_config(root)
    scaffold(root, config)
    groups = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
        "dependency-groups"
    ]
    expected = root_groups(config)
    assert groups["dev"] == expected["dev"]
    assert groups["docs"] == expected["docs"]


def _commons_lib(tmp_path: Path, packages: list[str]) -> tuple[Path, KilnConfig]:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_LIB,
        name="demo-lib",
        packages=[f"packages/{p}" for p in packages],
    )
    loaded = load_config(tmp_path)
    scaffold(tmp_path, loaded)
    return tmp_path, loaded


def test_member_named_like_the_requirement_has_no_self_dependency(
    tmp_path: Path,
) -> None:
    root, _ = _commons_lib(tmp_path, ["rn-forge-commons", "rn-forge-cli"])
    document = _toml(root / "packages/rn-forge-commons/pyproject.toml")
    names = [distribution(d) for d in document["project"]["dependencies"]]
    assert "rn-forge-commons" not in names


def test_other_members_keep_the_requirement(tmp_path: Path) -> None:
    root, _ = _commons_lib(tmp_path, ["rn-forge-commons", "rn-forge-cli"])
    document = _toml(root / "packages/rn-forge-cli/pyproject.toml")
    assert "rn-forge-commons>=0.10.8,<0.11" in document["project"]["dependencies"]


def test_a_lone_required_member_passes_the_check(tmp_path: Path) -> None:
    root, config = _commons_lib(tmp_path, ["rn-forge-commons"])
    findings = rn_forge_deps.check(config, root)
    assert [f for f in findings if f.code == "deps.required-missing"] == []


def test_lib_members_have_no_ruff_table(tmp_path: Path) -> None:
    root, _ = _scaffolded(tmp_path, ArchetypeName.PYTHON_LIB)
    for member in ("demo-alpha", "demo-beta"):
        document = _toml(root / "packages" / member / "pyproject.toml")
        assert "ruff" not in document["tool"]
    ignores = _toml(root / "pyproject.toml")["tool"]["ruff"]["lint"]["per-file-ignores"]
    assert sorted(ignores["**/tests/*"]) == ["ANN", "D", "PLR2004", "S101", "TID251"]


def test_other_archetypes_keep_theirs(tmp_path: Path) -> None:
    root, _ = _scaffolded(tmp_path, ArchetypeName.PYTHON_APP)
    ignores = _toml(root / "pyproject.toml")["tool"]["ruff"]["lint"]["per-file-ignores"]
    assert sorted(ignores["tests/*"]) == ["ANN", "D", "PLR2004", "S101", "TID251"]


def test_kiln_new_packages_keep_their_starter(tmp_path: Path) -> None:
    root, config = _scaffolded(tmp_path, ArchetypeName.PYTHON_LIB)
    cycle.apply(root, starters="")
    for package in ("demo-alpha", "demo-beta"):
        module = package.replace("-", "_")
        member = root / "packages" / package
        assert (member / "src" / module / "settings.py").is_file()
        assert (member / "tests/test_settings.py").is_file()
        assert (member / "tests/test_package.py").is_file()


def test_requires_python_follows_the_pin() -> None:
    assert REQUIRES_PYTHON == ">=3.14"


def _pyprojects(root: Path) -> list[Path]:
    return [root / "pyproject.toml", *sorted(root.glob("packages/*/pyproject.toml"))]


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB]
)
def test_every_table_follows_a_blank_line(
    archetype: str, rendered: Callable[[str], Path]
) -> None:
    for path in _pyprojects(rendered(archetype)):
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines):
            if number and line.startswith("["):
                assert lines[number - 1] == "", f"{path}:{number + 1}"
            if number:
                assert lines[number - 1] or line, f"{path}:{number + 1}"


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB]
)
def test_pyright_keys_are_sorted(
    archetype: str, rendered: Callable[[str], Path]
) -> None:
    text = (rendered(archetype) / "pyproject.toml").read_text(encoding="utf-8")
    keys = list(tomllib.loads(text)["tool"]["pyright"])
    assert keys == sorted(keys)
    expected = ["reportMissingTypeStubs", "typeCheckingMode", "venv", "venvPath"]
    if archetype == ArchetypeName.PYTHON_LIB:
        expected = ["include", *expected]
    assert keys == expected


def test_tidy_is_idempotent(tmp_path: Path, rendered: Callable[[str], Path]) -> None:
    source = (rendered(ArchetypeName.PYTHON_TOOL) / "pyproject.toml").read_bytes()
    copy = tmp_path / "pyproject.toml"
    copy.write_bytes(source)
    python_pyproject.tidy(copy)
    python_pyproject.tidy(copy)
    assert copy.read_bytes() == source


@pytest.mark.parametrize(
    ("archetype", "backend", "extra"),
    [
        (ArchetypeName.PYTHON_WEB_API, "fastapi", ""),
        (ArchetypeName.PYTHON_WEB_API, "django", ""),
        (ArchetypeName.PYTHON_WEB_APP, "fastapi", 'frontend = "angular"'),
    ],
)
def test_web_api_member_has_no_console_script(
    tmp_path: Path, archetype: str, backend: str, extra: str
) -> None:
    config_path = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(
        f"""
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "{archetype}"

[archetype."{archetype}"]
backend = "{backend}"
{extra}
""",
        encoding="utf-8",
    )
    config = load_config(tmp_path)
    scaffold(tmp_path, config)
    member = tmp_path / members(config)[0]
    document = tomllib.loads((member / "pyproject.toml").read_text(encoding="utf-8"))
    assert "scripts" not in document["project"]
    [init] = (member / "src").glob("*/__init__.py")
    assert init.read_text(encoding="utf-8") == ""


def test_package_preflight_refuses_a_bad_name(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_LIB)
    with pytest.raises(AppException, match="generate.invalid-name"):
        python_scaffold.package_preflight(root, load_config(root), "Bad_Name")


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB],
)
def test_every_pytest_table_declares_the_slow_marker(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    config = load_config(root)
    scaffold(root, config)
    tables = [
        tool["pytest"]["ini_options"]
        for relative in pyproject_paths(config)
        if "pytest"
        in (
            tool := tomllib.loads((root / relative).read_text(encoding="utf-8")).get(
                "tool", {}
            )
        )
    ]
    assert tables
    for table in tables:
        assert table["markers"] == ["slow: left out by task validate:quick"]


def test_pytest_accepts_the_slow_marker_when_it_is_strict(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_TOOL)
    scaffold(root, load_config(root))
    test = root / "tests" / "test_marked.py"
    test.parent.mkdir(exist_ok=True)
    test.write_text(
        "import pytest\n\n\n@pytest.mark.slow\ndef test_marked() -> None:\n    pass\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "--strict-markers", str(test)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
