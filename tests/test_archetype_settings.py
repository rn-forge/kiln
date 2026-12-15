"""The typed reads of the [archetype] table and the values derived from it."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.kiln.config import (
    KilnConfig,
    api_module,
    api_package,
    api_settings,
    docs_members,
    import_contracts,
    member_module,
    members,
    package_module,
    part,
    raw_imports,
    release_group,
    web_project,
    web_settings,
)
from rn_forge.kiln.modules.node.config import NodeReleasePart, WebPart
from rn_forge.kiln.modules.python.config import ApiPart
from tests.conftest import write_config
from rn_forge.kiln.constants import ArchetypeName

DERIVED = [
    (ArchetypeName.PYTHON_APP, {}, ((), (), None, None, None, "demo")),
    (ArchetypeName.PYTHON_TOOL, {}, ((), (), None, None, None, "demo")),
    (
        ArchetypeName.PYTHON_LIB,
        {"packages": ["packages/a"]},
        (("packages/a",), ("packages/a",), None, None, None, "demo"),
    ),
    (
        ArchetypeName.PYTHON_WEB_API,
        {"backend": "fastapi"},
        (("apps/api",), (), "demo-api", "demo_api", None, "demo"),
    ),
    (
        ArchetypeName.PYTHON_WEB_APP,
        {"backend": "fastapi", "frontend": "angular"},
        (("apps/api",), (), "demo-api", "demo_api", "web", "demo"),
    ),
    (ArchetypeName.NODE_LIB, {}, ((), (), None, None, None, "demo")),
    (
        ArchetypeName.DOCS_SITE,
        {"sonar": False},
        ((), (), None, None, None, "demo"),
    ),
]


@pytest.mark.parametrize(("archetype", "extra", "expected"), DERIVED)
def test_derived_values_per_archetype(
    tmp_path: Path,
    archetype: str,
    extra: dict[str, object],
    expected: tuple[object, ...],
) -> None:
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    config = KilnConfig.load(tmp_path)
    assert (
        members(config),
        docs_members(config),
        api_package(config),
        api_module(config),
        web_project(config),
        package_module(config),
    ) == expected


def test_part_is_the_settings_or_none(tmp_path: Path) -> None:
    write_config(
        tmp_path / "app",
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        backend="fastapi",
        frontend="angular",
    )
    write_config(tmp_path / "lib", ArchetypeName.NODE_LIB, name="demo")
    app = KilnConfig.load(tmp_path / "app")
    lib = KilnConfig.load(tmp_path / "lib")
    assert part(app, ApiPart) is app.settings
    assert part(app, WebPart) is app.settings
    assert part(app, NodeReleasePart) is None
    release = part(lib, NodeReleasePart)
    assert release is not None
    assert release.release_group == "fixed"


def test_member_module_reads_the_modules_table(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_LIB,
        name="demo",
        packages=["packages/rn-forge-commons"],
        tail='\n[archetype.modules]\n"packages/rn-forge-commons" = "rn_forge.commons"\n',
    )
    config = KilnConfig.load(tmp_path)
    assert member_module(config, "packages/rn-forge-commons") == "rn_forge.commons"
    assert member_module(config, "packages/x-y") == "x_y"


def test_named_accessors_match_the_part(tmp_path: Path) -> None:
    write_config(
        tmp_path / "web",
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        backend="fastapi",
        frontend="angular",
    )
    write_config(tmp_path / "app", ArchetypeName.PYTHON_APP, name="demo")
    web = KilnConfig.load(tmp_path / "web")
    app = KilnConfig.load(tmp_path / "app")
    assert api_settings(web) is web.settings
    assert web_settings(web) is web.settings
    assert api_settings(app) is None
    assert web_settings(app) is None
    assert raw_imports(app) == ()
    assert import_contracts(app) == "kiln"
    assert release_group(app) == "fixed"
