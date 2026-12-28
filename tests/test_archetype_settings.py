"""The typed reads of the [archetype] table and the values derived from it."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.lang.models import ModelValidationError
from rn_forge.kiln.config import (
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
from rn_forge.kiln.composition.manager import load as load_config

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
    (
        ArchetypeName.PYTHON_WEB_API,
        {"backend": "fastapi", "packages": ["packages/render-engine"]},
        (
            ("apps/api", "packages/render-engine"),
            (),
            "demo-api",
            "demo_api",
            None,
            "demo",
        ),
    ),
    (
        ArchetypeName.PYTHON_WEB_APP,
        {
            "backend": "fastapi",
            "frontend": "angular",
            "packages": ["packages/render-engine"],
        },
        (
            ("apps/api", "packages/render-engine"),
            (),
            "demo-api",
            "demo_api",
            "web",
            "demo",
        ),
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
    config = load_config(tmp_path)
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
    app = load_config(tmp_path / "app")
    lib = load_config(tmp_path / "lib")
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
    config = load_config(tmp_path)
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
    web = load_config(tmp_path / "web")
    app = load_config(tmp_path / "app")
    assert api_settings(web) is web.settings
    assert web_settings(web) is web.settings
    assert api_settings(app) is None
    assert web_settings(app) is None
    assert raw_imports(app) == ()
    assert import_contracts(app) == "kiln"
    assert release_group(app) == "fixed"


def test_a_web_member_module_reads_the_modules_table(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        backend="fastapi",
        frontend="angular",
        packages=["packages/render-engine", "packages/x-y"],
        tail='\n[archetype.modules]\n"packages/render-engine" = "video.render"\n',
    )
    config = load_config(tmp_path)
    assert member_module(config, "packages/render-engine") == "video.render"
    assert member_module(config, "packages/x-y") == "x_y"


@pytest.mark.parametrize(
    ("archetype", "extra"),
    [
        (ArchetypeName.PYTHON_APP, {}),
        (ArchetypeName.PYTHON_TOOL, {}),
        (ArchetypeName.PYTHON_WEB_API, {"backend": "fastapi"}),
        (
            ArchetypeName.PYTHON_WEB_APP,
            {"backend": "fastapi", "frontend": "angular"},
        ),
    ],
)
@pytest.mark.parametrize(
    "entry", ["src/core", "packages/Core", "packages/core_x", "packages/"]
)
def test_an_application_package_must_live_under_packages(
    tmp_path: Path, archetype: str, extra: dict[str, str], entry: str
) -> None:
    write_config(tmp_path, archetype, name="demo", packages=[entry], **extra)
    with pytest.raises(ModelValidationError) as raised:
        load_config(tmp_path)
    assert repr(entry) in raised.value.message
    assert "packages/<kebab-name>" in raised.value.message


def test_a_web_package_is_not_the_api_dir(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_WEB_API,
        name="demo",
        tail='\n[archetype]\napi_dir = "packages/api"\npackages = ["packages/api"]\n',
    )
    with pytest.raises(ModelValidationError) as raised:
        load_config(tmp_path)
    assert "is the API member's api_dir" in raised.value.message


def test_a_lib_package_path_is_not_checked(tmp_path: Path) -> None:
    write_config(
        tmp_path, ArchetypeName.PYTHON_LIB, name="demo", packages=["libs/alpha"]
    )
    assert members(load_config(tmp_path)) == ("libs/alpha",)


_WEB_APP = {"backend": "fastapi", "frontend": "angular"}


def test_dev_ports_default_to_8000_and_4200(tmp_path: Path) -> None:
    write_config(tmp_path, ArchetypeName.PYTHON_WEB_APP, name="demo", **_WEB_APP)
    config = load_config(tmp_path)
    assert api_settings(config).api_port == 8000
    assert web_settings(config).web_port == 4200


@pytest.mark.parametrize("key", ["api_port", "web_port"])
@pytest.mark.parametrize("port", [0, 65536])
def test_a_dev_port_out_of_range_is_refused(
    tmp_path: Path, key: str, port: int
) -> None:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        **_WEB_APP,
        tail=f"{key} = {port}\n",
    )
    with pytest.raises(ModelValidationError) as raised:
        load_config(tmp_path)
    assert f"archetype.{key}" in raised.value.message
    assert "Extra inputs" not in raised.value.message


def test_equal_dev_ports_are_refused(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        **_WEB_APP,
        tail="api_port = 8010\nweb_port = 8010\n",
    )
    with pytest.raises(ModelValidationError) as raised:
        load_config(tmp_path)
    for text in ("api_port", "web_port", "8010"):
        assert text in raised.value.message
    assert "Extra inputs" not in raised.value.message


def test_an_archetype_takes_only_the_ports_it_serves(tmp_path: Path) -> None:
    api = tmp_path / "api"
    write_config(
        api,
        ArchetypeName.PYTHON_WEB_API,
        name="demo",
        backend="fastapi",
        tail="api_port = 8010\n",
    )
    assert api_settings(load_config(api)).api_port == 8010
    refused = [
        (ArchetypeName.PYTHON_WEB_API, "web_port"),
        (ArchetypeName.PYTHON_APP, "api_port"),
        (ArchetypeName.PYTHON_APP, "web_port"),
    ]
    for archetype, key in refused:
        root = tmp_path / f"{archetype}-{key}"
        write_config(
            root, archetype, name="demo", tail=f"\n[archetype]\n{key} = 8010\n"
        )
        with pytest.raises(ModelValidationError) as raised:
            load_config(root)
        assert f"archetype.{key}" in raised.value.message
