"""`config.toml` explains every option."""

from __future__ import annotations

import tomllib
from importlib.util import find_spec
from pathlib import Path

import pytest
import yaml

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.composition import catalog
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.modules.core.config.schema import RootConfig
from rn_forge.kiln.modules.docs import artifacts as docs_artifacts
from tests.conftest import write_config
from tests.test_config_owners import CELLS
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

CONFIG = Path(".rn-forge") / "kiln" / "config.toml"


def _config(
    name: str = ArchetypeName.PYTHON_TOOL, **sections: dict[str, object]
) -> KilnConfig:
    flags: dict[str, object] = {
        "repository": {"name": "demo", "owner": "rn-forge", "archetype": name},
        **sections,
    }
    return ConfigManager().resolve(flags=flags)


def _written(tmp_path: Path, config: KilnConfig) -> str:
    catalog.write(tmp_path, config)
    return (tmp_path / CONFIG).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", archetypes.shipped())
def test_every_field_described(name: str) -> None:
    specs = catalog.for_archetype(name)

    assert specs
    assert [spec.path for spec in specs if not spec.description.strip()] == []


@pytest.mark.parametrize("name", archetypes.shipped())
def test_every_option_has_a_kind(name: str) -> None:
    kinds = {"choice", "bool", "int", "str", "list", "other"}
    specs = catalog.for_archetype(name)

    assert {spec.kind for spec in specs} <= kinds
    assert [spec.path for spec in specs if spec.choices and spec.kind == "other"] == []
    index = {spec.path: spec for spec in specs}
    assert index["ci.doctor_full"].kind == "choice"
    assert index["repository.owner"].kind == "str"
    assert index["cli"].kind == "other"


@pytest.mark.parametrize("name", archetypes.shipped())
def test_retired_keys_are_not_options(name: str) -> None:
    retired = {
        "ci.provider",
        "ci.hooks.docs",
        "ci.sonar_organization",
        "archetype.admin_ui",
        "docs.profile",
        "docs.external_url",
    }

    assert retired.isdisjoint(spec.path for spec in catalog.for_archetype(name))


def test_choices_and_defaults() -> None:
    index = {
        spec.path: spec for spec in catalog.for_archetype(ArchetypeName.PYTHON_TOOL)
    }

    doctor_full = index["ci.doctor_full"]
    assert doctor_full.choices == ("default-branch", "every-run")
    assert doctor_full.default == "every-run"
    assert doctor_full.module == "cicd"
    release = index["ci.release"]
    assert release.default is None
    assert release.default_note
    assert index["docs.site_dir"].module == "docs"
    assert index["repository.name"].module == "core"
    assert "cli" in index
    assert "lifecycle" in index


def test_raw_imports_is_described() -> None:
    index = {
        spec.path: spec for spec in catalog.for_archetype(ArchetypeName.PYTHON_TOOL)
    }

    spec = index["archetype.raw_imports"]
    assert spec.description.strip()
    assert spec.default == []


def test_commented_render(tmp_path: Path) -> None:
    text = _written(tmp_path, _config())

    spec = {s.path: s for s in catalog.for_archetype(ArchetypeName.PYTHON_TOOL)}[
        "ci.doctor_full"
    ]
    expected = [f"# {line}" for line in spec.description.splitlines()]
    expected += [
        '# One of: "default-branch", "every-run".',
        '# Default: "every-run".',
        '# doctor_full = "every-run"',
    ]
    lines = text.splitlines()
    at = lines.index('# doctor_full = "every-run"')
    assert lines[at - len(expected) + 1 : at + 1] == expected


def test_none_default_commented(tmp_path: Path) -> None:
    text = _written(tmp_path, _config())

    assert '# release = "tag-exists"' in text.splitlines()
    assert not [line for line in text.splitlines() if line.startswith("release =")]

    pinned = _written(
        tmp_path / "pinned", _config(ArchetypeName.PYTHON_LIB, ci={"release": "pypi"})
    )
    assert 'release = "pypi"' in pinned.splitlines()


def test_catalog_config_round_trips_through_load(tmp_path: Path) -> None:
    config = _config(
        ArchetypeName.PYTHON_LIB,
        ci={
            "jobs": [{"name": "extra", "uses": "./.github/workflows/extra.yml"}],
            "hooks": {"setup": ["./.github/actions/setup-node"]},
        },
        docs={"mkdocs": {"theme": {"font": {"text": "x"}}}},
        tasks={"includes": [{"namespace": "self", "taskfile": "tasks/self.yml"}]},
        archetype={ArchetypeName.PYTHON_LIB: {"packages": ["packages/a"]}},
    )
    first = _written(tmp_path, config)

    loaded = load_config(tmp_path)

    assert catalog.set_paths(loaded.document) == catalog.set_paths(config.document)
    assert loaded.document.model_dump() == config.document.model_dump()
    again = tmp_path / "again"
    assert _written(again, loaded) == first


def test_repository_name_description_says_which_files_follow_it() -> None:
    specs = {
        spec.path: spec for spec in catalog.for_archetype(ArchetypeName.PYTHON_TOOL)
    }

    description = specs["repository.name"].description
    assert "generated files follow" in description
    assert "seeded files keep" in description
    assert "renames them" not in description


def test_render_puts_a_tables_scalars_first_whatever_the_key_order() -> None:
    commands = [{"name": "hello", "target": "demo.commands:hello"}]
    last = catalog.render(
        _config(cli={"name": "demo", "commands": commands}),
        header=catalog.CONFIG_HEADER,
    )
    first = catalog.render(
        _config(cli={"commands": commands, "name": "demo"}),
        header=catalog.CONFIG_HEADER,
    )

    assert first == last
    assert '[cli]\nname = "demo"\n\n[[cli.commands]]' in first


def _render(root: Path) -> str:
    return catalog.render(load_config(root), header=catalog.CONFIG_HEADER)


def test_set_paths_names_leaves_not_tables(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        tail=(
            '\n[tasks]\nincludes = [{ namespace = "self", taskfile = "t.yml" }]\n'
            'extra_refs = { test = ["self:check"] }\n'
        ),
    )

    paths = catalog.set_paths(load_config(tmp_path).document)

    assert "tasks.extra_refs" in paths
    assert paths.isdisjoint({"docs", "docs.site_dir", "tasks.extra_refs.test"})


def test_an_unset_key_is_written_commented_with_its_default(tmp_path: Path) -> None:
    text = _render(write_config(tmp_path))

    assert '# site_dir = ".docs-site"' in text
    assert '# Default: ".docs-site".' in text
    assert "\nsite_dir =" not in text


def test_a_hand_set_default_stays_active(tmp_path: Path) -> None:
    text = _render(write_config(tmp_path, docs_extra='site_dir = ".docs-site"\n'))

    assert '\nsite_dir = ".docs-site"' in text


def test_an_unset_dict_table_is_written_commented(tmp_path: Path) -> None:
    text = _render(write_config(tmp_path))

    assert "# [tasks.extra_refs]" in text
    assert "\n[tasks.extra_refs]" not in text


@pytest.mark.parametrize(("archetype", "extra", "expected"), CELLS)
def test_a_sparse_render_round_trips(
    tmp_path: Path,
    archetype: str,
    extra: dict[str, object],
    expected: tuple[object, ...],
) -> None:
    del expected
    root = write_config(tmp_path, archetype, name="demo", **extra)  # type: ignore[arg-type]
    loaded = load_config(root)
    (root / CONFIG).write_text(
        catalog.render(loaded, header=catalog.CONFIG_HEADER), encoding="utf-8"
    )

    again = load_config(root)

    assert again.document.model_dump() == loaded.document.model_dump()
    assert catalog.set_paths(again.document) == catalog.set_paths(loaded.document)


def test_a_commented_key_follows_a_changed_default(
    tmp_path: Path, changed_site_dir: str
) -> None:
    root = write_config(tmp_path)

    assert load_config(root).docs_site_dir == changed_site_dir
    assert f'# site_dir = "{changed_site_dir}"' in _render(root)


def test_the_source_layer_is_gone() -> None:
    assert "source" not in RootConfig.model_fields
    assert find_spec("rn_forge.kiln.modules.core.config.sources") is None


def test_archetype_options_are_flat() -> None:
    paths = [spec.path for spec in catalog.for_archetype(ArchetypeName.PYTHON_WEB_APP)]

    assert "archetype.frontend" in paths
    assert "archetype.api_dir" in paths
    assert not [path for path in paths if path.startswith("archetype.python-")]


def _site_description(config: KilnConfig, root: Path) -> str:
    mkdocs = docs_artifacts.render(config, root)[0]
    line = next(
        line
        for line in mkdocs.content.splitlines()
        if line.startswith("site_description:")
    )
    return yaml.safe_load(line)["site_description"]


@pytest.mark.parametrize(
    "name",
    [ArchetypeName.PYTHON_APP, ArchetypeName.NODE_LIB, ArchetypeName.DOCS_SITE],
)
def test_an_unset_repository_description_is_written_commented(
    tmp_path: Path, name: str
) -> None:
    sections: dict[str, object] = (
        {"ci": {"sonar": False}} if name == ArchetypeName.DOCS_SITE else {}
    )
    config = _config(name, **sections)
    lines = _written(tmp_path, config).splitlines()

    spec = {s.path: s for s in catalog.for_archetype(name)}["repository.description"]
    (at,) = [i for i, line in enumerate(lines) if line.startswith("# description = ")]
    assert f"# {spec.description.splitlines()[0]}" in lines[:at]
    assert tomllib.loads(lines[at].removeprefix("# "))["description"] == (
        _site_description(config, tmp_path)
    )

    chosen = _config(
        name,
        repository={
            "name": "demo",
            "owner": "rn-forge",
            "archetype": name,
            "description": "A demo.",
        },
        **sections,
    )
    assert 'description = "A demo."' in _written(tmp_path, chosen).splitlines()


def test_the_comment_for_required_names_both_checks() -> None:
    specs = {
        spec.path: spec for spec in catalog.for_archetype(ArchetypeName.PYTHON_TOOL)
    }

    description = specs["ci.jobs[].required"].description
    assert "`checks-ok`" in description
    assert "`ci-ok`" in description


def test_a_commented_description_does_not_become_a_setting(tmp_path: Path) -> None:
    first = _written(tmp_path, _config())

    loaded = load_config(tmp_path)

    assert loaded.document.repository.description is None
    assert _render(tmp_path) == first
