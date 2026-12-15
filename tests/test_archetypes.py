"""The archetype manifests."""

from __future__ import annotations

import pytest
from tests.conftest import write_config

from rn_forge.commons.exceptions import AppException

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig, WebAppSettings, settings_model
from rn_forge.kiln.modules.core.config.schema import ArchetypeSettings
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.modules.registry import builtin

PYTHON_ARCHETYPES = [
    "python-app",
    "python-lib",
    "python-tool",
    "python-web-api",
    "python-web-app",
]
WEB_ARCHETYPES = ["python-web-api", "python-web-app"]


def _web_root(
    tmp_path, archetype: str, backend: str, frontend: str | None = None
) -> object:
    lines = [
        "schema_version = 1",
        "",
        "[repository]",
        'name = "demo"',
        'owner = "rn-forge"',
        f'archetype = "{archetype}"',
        "",
        f'[archetype."{archetype}"]',
        f'backend = "{backend}"',
    ]
    if frontend is not None:
        lines.append(f'frontend = "{frontend}"')
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def test_archetype_manifests_carry_a_description() -> None:
    for name in archetypes.shipped():
        assert archetypes.load(name).description.strip()


def test_every_python_archetype_is_shipped() -> None:
    assert [
        n for n in archetypes.shipped() if n not in ("node-lib", "docs-site")
    ] == PYTHON_ARCHETYPES


def test_docs_site_manifest_loads_without_code_tooling() -> None:
    archetype = archetypes.load("docs-site")
    assert archetype.name == "docs-site"
    assert archetype.description == (
        "A docs site with no code: design documents, specs and decisions"
    )
    assert archetype.modules == [
        "core",
        "docs",
        "tasks",
        "cicd",
        "instructions",
    ]
    assert archetype.forbidden_tools == ["uv", "mkdocs", "kiln"]
    assert archetype.required_validate == [
        "kiln:doctor",
        "ci:lint:workflows",
        "quality:lint:markdown",
        "quality:lint:toml",
        "quality:lint:yaml",
    ]
    assert archetype.dependencies.required == []
    assert archetype.dependencies.allowed == []
    assert len(builtin().for_archetype(archetype)) == len(archetype.modules)


@pytest.mark.parametrize("name", PYTHON_ARCHETYPES)
def test_every_python_archetype_manifest_loads(name: str) -> None:
    archetype = archetypes.load(name)
    assert archetype.name == name
    expected = ["core", "python"]
    if name == "python-web-app":
        expected.append("node")
    assert archetype.modules == [*expected, "docs", "tasks", "cicd", "instructions"]
    assert "rn-forge-commons" in archetype.dependencies.required
    assert set(archetype.dependencies.required) <= set(archetype.dependencies.allowed)
    assert "kiln" in archetype.forbidden_tools
    assert "kiln:doctor" in archetype.required_validate
    assert len(builtin().for_archetype(archetype)) == len(archetype.modules)


def test_a_manifest_naming_an_unregistered_module_is_refused_by_name() -> None:
    archetype = archetypes.load("python-app").model_copy(
        update={"modules": ["core", "conjured"]}
    )
    with pytest.raises(AppException, match="conjured"):
        builtin().for_archetype(archetype)


@pytest.mark.parametrize("name", ["python_tool", "python_app"])
def test_an_archetype_name_with_underscores_is_refused(repo, name) -> None:
    with pytest.raises(AppException, match="Unknown archetype"):
        KilnConfig.load(repo(archetype=name))


def test_an_unknown_archetype_is_refused_naming_what_ships() -> None:
    with pytest.raises(AppException, match="Unknown archetype 'python-hovercraft'"):
        archetypes.load("python-hovercraft")


def test_lifecycle_and_mkdocs_adjust_the_manifest(repo) -> None:
    archetype = archetypes.for_config(
        KilnConfig.load(repo(archetype="python-app", lifecycle=True, docs="mkdocs"))
    )
    assert "rn-forge-tooling" in archetype.dependencies.required
    assert "docs:build" in archetype.required_validate


def test_python_tool_implies_lifecycle(repo) -> None:
    tool = KilnConfig.load(repo(archetype="python-tool", lifecycle=False))
    assert tool.lifecycle is True
    assert "rn-forge-tooling" in archetypes.for_config(tool).dependencies.required


def test_python_app_without_lifecycle_stays_false(repo) -> None:
    assert KilnConfig.load(repo(archetype="python-app")).lifecycle is False


@pytest.mark.parametrize(
    ("archetype", "backend", "frontend"),
    [
        ("python-web-api", "fastapi", None),
        ("python-web-api", "django", None),
        ("python-web-app", "fastapi", "angular"),
        ("python-web-app", "django", "angular"),
    ],
)
def test_for_config_required_is_commons_cli_web_then_framework(
    tmp_path, archetype: str, backend: str, frontend: str | None
) -> None:
    """for_config's required set is commons, cli, web, framework, in order;
    allowed adds auth, sqlalchemy and data."""
    config = KilnConfig.load(_web_root(tmp_path, archetype, backend, frontend))
    resolved = archetypes.for_config(config)
    assert resolved.dependencies.required == [
        "rn-forge-commons",
        "rn-forge-cli",
        "rn-forge-web",
        f"rn-forge-{backend}",
    ]
    assert set(resolved.dependencies.allowed) == {
        *resolved.dependencies.required,
        "rn-forge-auth",
        "rn-forge-sqlalchemy",
        "rn-forge-data",
    }


def test_a_web_archetype_without_lifecycle_carries_no_tooling(
    tmp_path,
) -> None:
    config = KilnConfig.load(_web_root(tmp_path, "python-web-api", "fastapi"))
    resolved = archetypes.for_config(config)
    assert "rn-forge-tooling" not in resolved.dependencies.required
    assert "rn-forge-tooling" not in resolved.dependencies.allowed


@pytest.mark.parametrize("archetype", WEB_ARCHETYPES)
def test_an_unsupported_backend_is_rejected_naming_the_key(
    tmp_path, archetype: str
) -> None:
    from rn_forge.commons.lang.models import ModelValidationError

    root = _web_root(tmp_path, archetype, "flask")
    with pytest.raises(ModelValidationError, match=r"archetype\..*\.backend"):
        KilnConfig.load(root)


def test_an_unsupported_frontend_is_rejected_naming_the_key(tmp_path) -> None:
    from rn_forge.commons.lang.models import ModelValidationError

    root = _web_root(tmp_path, "python-web-app", "django", "vue")
    with pytest.raises(ModelValidationError, match=r"archetype\..*\.frontend"):
        KilnConfig.load(root)


def test_an_old_framework_config_key_is_rejected(tmp_path) -> None:
    from rn_forge.commons.lang.models import ModelValidationError

    root = tmp_path
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        "schema_version = 1\n\n"
        "[repository]\n"
        'name = "demo"\n'
        'owner = "rn-forge"\n'
        'archetype = "python-web-api"\n\n'
        '[archetype."python-web-api"]\n'
        'framework = "fastapi"\n',
        encoding="utf-8",
    )
    with pytest.raises(ModelValidationError, match="framework"):
        KilnConfig.load(root)


def test_a_web_app_table_under_a_python_app_config_is_rejected(
    tmp_path,
) -> None:
    root = tmp_path
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        "schema_version = 1\n\n"
        "[repository]\n"
        'name = "demo"\n'
        'owner = "rn-forge"\n'
        'archetype = "python-app"\n\n'
        '[archetype."python-web-app"]\n'
        'backend = "django"\n',
        encoding="utf-8",
    )
    with pytest.raises(AppException, match=r"archetype\.python-web-app"):
        KilnConfig.load(root)


def test_requirement_is_a_range() -> None:
    assert archetypes.requirement("rn-forge-cli") == "rn-forge-cli>=0.2.6,<0.3"


def test_every_tag_is_pinned() -> None:
    import re

    assert set(archetypes.RN_FORGE_TAGS) == {
        "rn-forge-commons",
        "rn-forge-cli",
        "rn-forge-tooling",
        "rn-forge-web",
        "rn-forge-auth",
        "rn-forge-django",
        "rn-forge-fastapi",
        "rn-forge-sqlalchemy",
        "rn-forge-data",
    }
    for key, tag in archetypes.RN_FORGE_TAGS.items():
        assert re.fullmatch(rf"{key}-v\d+\.\d+\.\d+", tag)


def test_floors_are_pykit_release_17() -> None:
    assert archetypes.RN_FORGE_TAGS == {
        "rn-forge-commons": "rn-forge-commons-v0.10.8",
        "rn-forge-cli": "rn-forge-cli-v0.2.6",
        "rn-forge-tooling": "rn-forge-tooling-v0.5.2",
        "rn-forge-web": "rn-forge-web-v0.5.1",
        "rn-forge-auth": "rn-forge-auth-v0.2.5",
        "rn-forge-django": "rn-forge-django-v0.7.5",
        "rn-forge-fastapi": "rn-forge-fastapi-v0.5.7",
        "rn-forge-sqlalchemy": "rn-forge-sqlalchemy-v0.2.8",
        "rn-forge-data": "rn-forge-data-v0.1.8",
    }


@pytest.mark.parametrize("name", ["python-web-api", "python-web-app"])
def test_web_archetypes_allow_auth_sqlalchemy_and_data(name: str) -> None:
    dependencies = archetypes.load(name).dependencies
    extras = ["rn-forge-auth", "rn-forge-sqlalchemy", "rn-forge-data"]
    assert dependencies.allowed == dependencies.required + extras
    for extra in extras:
        assert extra not in dependencies.required
    assert archetypes.requirement("rn-forge-auth") == "rn-forge-auth>=0.2.5,<0.3"


def test_app_and_tool_allow_data() -> None:
    for name in ("python-app", "python-tool"):
        dependencies = archetypes.load(name).dependencies
        assert "rn-forge-data" in dependencies.allowed
        assert "rn-forge-data" not in dependencies.required
    lib = archetypes.load("python-lib").dependencies
    assert lib.required == ["rn-forge-commons"]
    assert lib.allowed == ["rn-forge-commons", "rn-forge-tooling"]


def test_an_unpinned_distribution_is_refused() -> None:
    with pytest.raises(KeyError):
        archetypes.requirement("rn-forge-nope")


def test_kiln_takes_pykit_by_range() -> None:
    import re
    import tomllib
    from pathlib import Path

    text = (Path(__file__).parent.parent / "pyproject.toml").read_text("utf-8")
    dependencies = tomllib.loads(text)["project"]["dependencies"]
    ours = [d for d in dependencies if d.startswith("rn-forge-")]
    assert len(ours) == 3
    for requirement in ours:
        assert "@" not in requirement, requirement
        name = re.match(r"rn-forge-[a-z]+", requirement)
        assert name
        assert re.sub(r"\[[^\]]*\]", "", requirement) == archetypes.requirement(
            name.group(0)
        )


def test_devops_is_not_pinned() -> None:
    assert "rn-forge-devops" not in archetypes.RN_FORGE_TAGS


def test_no_archetype_allows_devops() -> None:
    for name in archetypes.shipped():
        assert "rn-forge-devops" not in archetypes.load(name).dependencies.allowed


@pytest.mark.parametrize("name", PYTHON_ARCHETYPES)
def test_required_validate_names_the_docs_tasks(tmp_path, name: str) -> None:
    lines = [
        "schema_version = 1",
        "",
        "[repository]",
        'name = "demo"',
        'owner = "rn-forge"',
        f'archetype = "{name}"',
        "",
        "[docs]",
        'profile = "mkdocs"',
    ]
    if name in WEB_ARCHETYPES:
        lines += ["", f'[archetype."{name}"]', 'backend = "fastapi"']
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text("\n".join(lines) + "\n", encoding="utf-8")
    required = archetypes.for_config(KilnConfig.load(tmp_path)).required_validate
    assert "docs:build" in required
    assert not [t for t in required if t.startswith(("docs:lint", "quality:lint:docs"))]


def _gate(tmp_path, archetype: str, extra: str = "") -> list[str]:
    lines = [
        "schema_version = 1",
        "",
        "[repository]",
        'name = "demo"',
        'owner = "rn-forge"',
        f'archetype = "{archetype}"',
    ]
    if archetype in WEB_ARCHETYPES:
        lines += ["", f'[archetype."{archetype}"]', 'backend = "fastapi"']
        if archetype == "python-web-app":
            lines.append('frontend = "angular"')
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text("\n".join(lines) + "\n" + extra, encoding="utf-8")
    return archetypes.for_config(KilnConfig.load(tmp_path)).required_validate


def test_licences_in_the_gate(tmp_path) -> None:
    assert "python:lint:licenses" in _gate(tmp_path / "on", "python-tool")
    off = _gate(tmp_path / "off", "python-tool", "\n[ci.checks]\nlicenses = false\n")
    assert "python:lint:licenses" not in off


def test_node_lib_gate(tmp_path) -> None:
    required = _gate(tmp_path, "node-lib")
    for task in ("node:lint:audit", "node:typecheck", "node:lint:licenses"):
        assert task in required
    assert "python:lint:licenses" not in required


def test_docs_site_gate(tmp_path) -> None:
    extra = '\n[docs]\nprofile = "mkdocs"\n\n[ci]\nsonar = false\nrelease = "none"\n'
    required = _gate(tmp_path, "docs-site", extra)
    assert "docs:build" in required
    assert not [t for t in required if t.startswith(("python:", "node:"))]
    assert not [t for t in required if t.endswith(":licenses")]


def test_web_app_typecheck(tmp_path) -> None:
    assert "node:typecheck" in _gate(tmp_path, "python-web-app")


@pytest.mark.parametrize("name", archetypes.shipped())
def test_required_validate_holds_the_yaml_check(name: str) -> None:
    required = archetypes.load(name).required_validate
    assert required[required.index("quality:lint:toml") + 1] == "quality:lint:yaml"


def test_every_manifest_names_a_settings_model() -> None:
    for name in archetypes.shipped():
        assert issubclass(settings_model(name), ArchetypeSettings)
    assert settings_model("python-web-app") is WebAppSettings
    assert settings_model("docs-site") is ArchetypeSettings


_CAPABILITIES = [
    ("python-app", "single", ["python"], True, False, ["tag-exists", "none"], {}),
    ("python-tool", "single", ["python"], True, False, ["tag-exists", "none"], {}),
    (
        "python-lib",
        "workspace",
        ["python"],
        True,
        False,
        ["tag-exists", "pypi", "none"],
        {},
    ),
    ("python-web-api", "web", ["python"], True, False, ["tag-exists", "none"], {}),
    (
        "python-web-app",
        "web",
        ["python", "node"],
        True,
        True,
        ["tag-exists", "none"],
        {},
    ),
    (
        "node-lib",
        "node",
        ["node"],
        False,
        False,
        ["nx-dispatch", "npm", "none"],
        {},
    ),
    (
        "docs-site",
        "docs",
        [],
        False,
        False,
        ["none"],
        {"docs.profile": "mkdocs", "ci.sonar": False},
    ),
]


@pytest.mark.parametrize(
    ("name", "layout", "stack", "python_product", "frontend", "releases", "fixed"),
    _CAPABILITIES,
)
def test_each_manifest_declares_its_capabilities(
    name, layout, stack, python_product, frontend, releases, fixed
) -> None:
    manifest = archetypes.load(name)
    assert manifest.layout == layout
    assert manifest.stack == stack
    assert manifest.python_product is python_product
    assert manifest.frontend is frontend
    assert manifest.releases == releases
    assert manifest.fixed == fixed


def test_only_python_tool_declares_lifecycle() -> None:
    assert [n for n in archetypes.shipped() if archetypes.load(n).lifecycle] == [
        "python-tool"
    ]


@pytest.mark.parametrize("name", archetypes.shipped())
def test_only_python_products_enable_the_python_module(name: str) -> None:
    manifest = archetypes.load(name)
    assert ("python" in manifest.modules) == manifest.python_product


def test_bans_leave_a_tooling_root_alone(tmp_path) -> None:
    write_config(tmp_path, "docs-site", name="demo", docs="mkdocs", sonar=False)
    path = tmp_path / "pyproject.toml"
    path.write_text(
        "[tool.uv]\nno-sources = true\n\n[dependency-groups]\ndev = []\n",
        encoding="utf-8",
    )
    before = path.read_text(encoding="utf-8")
    assert bans.reconcile(tmp_path, KilnConfig.load(tmp_path)) == []
    assert bans.reconcile(tmp_path, KilnConfig.load(tmp_path), write=False) == []
    assert path.read_text(encoding="utf-8") == before
