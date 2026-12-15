"""`KilnConfig` is the one owner of the section, archetype and name answers."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.kiln.config import (
    api_module,
    api_package,
    docs_members,
    part,
    web_project,
)
from rn_forge.kiln.config import SECTION_OWNERS, ConfigDocument, KilnConfig
from rn_forge.kiln.modules.cicd.config import CiConfig
from rn_forge.kiln.modules.core.config.schema import KilnPin, RootConfig
from rn_forge.kiln.modules.docs.config import DocsConfig
from rn_forge.kiln.modules.node.config import NodeReleasePart, WebPart
from rn_forge.kiln.modules.python.config import (
    ApiPart,
    ModulePart,
    PackagesPart,
    RawImportsPart,
)
from rn_forge.kiln.modules.registry import builtin
from rn_forge.kiln.modules.tasks.config import TasksConfig
from tests.conftest import write_config

SRC = Path(__file__).resolve().parents[1] / "src" / "rn_forge" / "kiln"


def test_only_config_reads_the_document_by_getattr() -> None:
    offenders = sorted(
        path.relative_to(SRC).as_posix()
        for path in SRC.rglob("*.py")
        if path != SRC / "config.py"
        and any(
            needle in path.read_text(encoding="utf-8")
            for needle in ("getattr(config.document", "getattr(self.document")
        )
    )
    assert offenders == []


def test_the_document_declares_every_module_section() -> None:
    declared = [
        k for k in ConfigDocument.model_fields if k not in RootConfig.model_fields
    ]
    assert declared == list(SECTION_OWNERS)
    assert set(SECTION_OWNERS.values()) <= {m.name for m in builtin().modules}


def test_config_reads_sections_without_getattr() -> None:
    text = (SRC / "config.py").read_text(encoding="utf-8")
    assert "getattr(" not in text
    assert "isinstance(section" not in text


def test_sections_default_as_today(tmp_path: Path) -> None:
    write_config(tmp_path, "python-tool", tail='\n[kiln]\nref = "v1.2.3"\n')
    config = KilnConfig.load(tmp_path)
    assert config.ci == CiConfig()
    assert config.docs == DocsConfig()
    assert config.tasks == TasksConfig()
    assert config.kiln_pin == KilnPin(ref="v1.2.3")


CELLS = [
    ("python-app", {}, (False, False, False, False, (), None, None)),
    (
        "python-lib",
        {"packages": ["packages/a"]},
        (True, False, False, False, ("packages/a",), None, None),
    ),
    (
        "python-web-api",
        {"backend": "fastapi"},
        (False, True, False, False, (), "demo-api", "demo_api"),
    ),
    (
        "python-web-app",
        {"backend": "fastapi", "frontend": "angular"},
        (False, True, True, False, (), "demo-api", "demo_api"),
    ),
    ("node-lib", {}, (False, False, False, True, (), None, None)),
    (
        "docs-site",
        {"docs": "mkdocs", "sonar": False},
        (False, False, False, False, (), None, None),
    ),
    ("python-tool", {}, (False, False, False, False, (), None, None)),
]


@pytest.mark.parametrize(("archetype", "extra", "expected"), CELLS)
def test_archetype_properties_answer_per_archetype(
    tmp_path: Path,
    archetype: str,
    extra: dict[str, object],
    expected: tuple[object, ...],
) -> None:
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    config = KilnConfig.load(tmp_path)
    assert (
        config.manifest.layout == "workspace",
        config.manifest.layout == "web",
        config.manifest.frontend,
        config.manifest.layout == "node",
        docs_members(config),
        api_package(config),
        api_module(config),
    ) == expected


@pytest.mark.parametrize(("archetype", "extra", "expected"), CELLS)
def test_every_archetype_validates_against_one_schema(
    tmp_path: Path,
    archetype: str,
    extra: dict[str, object],
    expected: tuple[object, ...],
) -> None:
    del expected
    write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    assert type(KilnConfig.load(tmp_path).document) is ConfigDocument


def test_module_name_is_the_one_conversion() -> None:
    from rn_forge.kiln.modules.core.names import module_name
    from rn_forge.kiln.modules.python import artifacts

    assert module_name("rn-forge-cli") == "rn_forge_cli"
    assert not hasattr(artifacts, "root_package")


def test_web_project_is_the_nx_project(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        "python-web-app",
        name="demo",
        backend="fastapi",
        frontend="angular",
        tail='web_dir = "apps/portal"\n',
    )
    assert web_project(KilnConfig.load(tmp_path)) == "web"


INDEPENDENT = '\n[archetype.node-lib]\nrelease_group = "independent"\n'


def test_release_group_defaults_to_fixed(tmp_path: Path) -> None:
    write_config(tmp_path / "lib", "node-lib", name="demo")
    write_config(tmp_path / "app", "python-app", name="demo")
    assert KilnConfig.load(tmp_path / "lib").settings.release_group == "fixed"
    assert part(KilnConfig.load(tmp_path / "app"), NodeReleasePart) is None


def test_release_group_reads_the_node_lib_table(tmp_path: Path) -> None:
    write_config(tmp_path / "ok", "node-lib", name="demo", tail=INDEPENDENT)
    assert KilnConfig.load(tmp_path / "ok").settings.release_group == "independent"
    write_config(
        tmp_path / "bad",
        "node-lib",
        name="demo",
        tail=INDEPENDENT.replace("independent", "loose"),
    )
    with pytest.raises(AppException):
        KilnConfig.load(tmp_path / "bad")


def test_each_part_lives_in_its_module() -> None:
    python = "rn_forge.kiln.modules.python.config"
    node = "rn_forge.kiln.modules.node.config"
    for part in (RawImportsPart, PackagesPart, ModulePart, ApiPart):
        assert part.__module__ == python
    for part in (WebPart, NodeReleasePart):
        assert part.__module__ == node


def test_kiln_config_derives_nothing_from_the_settings() -> None:
    removed = {
        "packages",
        "module_for",
        "raw_imports",
        "module",
        "import_contracts",
        "backend",
        "frontend",
        "release_group",
        "api_dir",
        "web_dir",
        "api_package",
        "api_module",
        "web_project",
        "docs_packages",
    }
    assert {name for name in removed if hasattr(KilnConfig, name)} == set()


def test_kiln_config_has_no_archetype_predicates() -> None:
    for name in ("is_workspace", "is_web", "is_web_app", "is_node_lib", "is_docs_site"):
        assert not hasattr(KilnConfig, name)


def test_src_compares_no_archetype_names() -> None:
    root = Path(__file__).parent.parent / "src" / "rn_forge" / "kiln"
    named = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*.py")
        if "ArchetypeName." in path.read_text()
    }
    assert named == {"modules/cicd/registry.py", "modules/instructions/artifacts.py"}
    registry = (root / "modules/cicd/registry.py").read_text().splitlines()
    end = registry.index(
        '"""The matrix\'s archetype columns: heading, archetype name."""'
    )
    assert all("ArchetypeName." not in line for line in registry[end:])
    forms = (
        '== "python-',
        '!= "python-',
        '== "node-lib"',
        '!= "node-lib"',
        '== "docs-site"',
        '!= "docs-site"',
    )
    for path in root.rglob("*.py"):
        text = path.read_text()
        assert not any(form in text for form in forms), path


def test_python_tool_installs_itself(tmp_path: Path) -> None:
    write_config(tmp_path, "python-tool", name="demo")
    assert KilnConfig.load(tmp_path).lifecycle is True
    other = tmp_path / "other"
    other.mkdir()
    write_config(other, "python-app", name="demo")
    assert KilnConfig.load(other).lifecycle is False


def test_no_selector_value_is_compared() -> None:
    needles = tuple(
        f'{name} {op} "' for name in ("backend", "frontend") for op in ("==", "!=")
    )
    offenders = sorted(
        path.relative_to(SRC).as_posix()
        for path in SRC.rglob("*")
        if path.suffix in (".py", ".j2")
        and any(needle in path.read_text(encoding="utf-8") for needle in needles)
    )
    assert offenders == []
