"""The config manager."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils
from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.lang.models import ModelValidationError

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import KilnConfig, WebAppSettings, root_verbs
from rn_forge.kiln.composition import manager as manager_module
from rn_forge.kiln.composition.catalog import set_paths
from rn_forge.kiln.composition.manager import ConfigManager, load
from rn_forge.kiln.modules.core.config.schema import SCHEMA_VERSION
from rn_forge.kiln.modules.python.config import LibSettings
from rn_forge.kiln.constants import DOCS_SITE_VERBS, ROOT_VERBS, ArchetypeName

FLAGS = {
    "repository": {
        "name": "demo",
        "owner": "rn-forge",
        "archetype": ArchetypeName.PYTHON_APP,
    }
}


def write_config(root: Path, text: str) -> Path:
    path = root / ".rn-forge" / "kiln" / "config.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return root


def write_layer(path: Path, document: dict[str, object]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DocumentUtils.dumps(document, ConfigFormat.TOML), encoding="utf-8")
    return path


def test_an_invalid_config_names_every_failing_key_by_dotted_path(
    tmp_path: Path,
) -> None:
    root = write_config(
        tmp_path,
        """
schema_version = 1

[repository]
archetype = "python-app"
archtype = "python-lib"

[docs]
site_dir = 3
""",
    )
    with pytest.raises(ModelValidationError) as caught:
        ConfigManager().load(root)
    kinds = {error.path: error.kind for error in caught.value.errors}
    assert kinds["repository.name"] == "missing"
    assert kinds["repository.archtype"] == "extra_forbidden"
    assert kinds["docs.site_dir"] == "string_type"
    assert "docs.site_dir" in caught.value.message


def test_a_starting_file_is_merged_under_the_flags_and_lists_replace(
    tmp_path: Path,
) -> None:
    layer = write_layer(
        tmp_path / "profile" / "config.toml",
        {
            "docs": {"site_dir": "public"},
            "tasks": {
                "includes": [
                    {"namespace": "a", "taskfile": "tasks/a.yml"},
                    {"namespace": "b", "taskfile": "tasks/b.yml"},
                ],
                "extra_refs": {"lint": ["c:lint"]},
            },
        },
    )
    flags = {
        **FLAGS,
        "docs": {"site_dir": "site"},
        "tasks": {"includes": [{"namespace": "c", "taskfile": "tasks/c.yml"}]},
    }
    config = ConfigManager().resolve(flags=flags, start=DocumentUtils.read(layer))
    document = config.to_document()

    assert document["tasks"]["includes"] == [
        {"namespace": "c", "taskfile": "tasks/c.yml"}
    ]
    assert document["tasks"]["extra_refs"] == {"lint": ["c:lint"]}
    assert document["docs"] == {"site_dir": "site", "port": 8080, "work": True}


def test_a_config_from_a_newer_schema_is_refused_naming_the_version_it_needs(
    tmp_path: Path,
) -> None:
    root = write_config(
        tmp_path,
        'schema_version = 2\n[repository]\nname = "x"\nowner = "rn-forge"\narchetype = "python-app"\n',
    )
    with pytest.raises(AppException) as caught:
        ConfigManager().load(root)
    assert "schema_version 2 needs a newer kiln" in caught.value.message


@pytest.mark.parametrize(
    ("archetype", "lifecycle"),
    [(ArchetypeName.PYTHON_TOOL, True), (ArchetypeName.PYTHON_APP, False)],
)
def test_new_python_tool_installs_itself(archetype: str, lifecycle: bool) -> None:
    resolution = ConfigManager().resolve(
        flags={
            "repository": {"name": "demo", "owner": "rn-forge", "archetype": archetype}
        }
    )
    assert KilnConfig(resolution.document).lifecycle is lifecycle


def test_the_manager_merges_through_dictutils_merge_layers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []
    original = DictUtils.merge_layers

    def spy(*layers, **kwargs):
        calls.append(tuple(name for name, _ in layers))
        return original(*layers, **kwargs)

    monkeypatch.setattr(manager_module.DictUtils, "merge_layers", spy)
    config = ConfigManager().resolve(flags=FLAGS)
    assert calls == [("defaults", "flags")]
    assert config.name == "demo"


def test_a_release_the_archetype_cannot_take_is_refused_at_load(tmp_path: Path) -> None:
    root = write_config(
        tmp_path,
        """
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "python-app"

[ci]
release = "pypi"
""",
    )
    with pytest.raises(AppException, match=r"ci\.release") as error:
        ConfigManager().load(root)
    assert not isinstance(error.value, ValueError)


def test_raw_imports_rejects_a_non_list(tmp_path: Path) -> None:
    root = write_config(
        tmp_path,
        """
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "python-tool"

[archetype.python-tool]
raw_imports = "src/demo/process.py"
""",
    )
    with pytest.raises(ModelValidationError) as caught:
        ConfigManager().load(root)
    assert "raw_imports" in caught.value.message


def test_new_writes_only_values_that_differ_from_the_default() -> None:
    flags = {
        "repository": {
            "name": "demo",
            "owner": "rn-forge",
            "archetype": ArchetypeName.PYTHON_APP,
        },
        "docs": {"site_dir": "public"},
    }

    resolution = ConfigManager().resolve(flags=flags)

    assert set_paths(resolution.document) == {
        "schema_version",
        "repository.name",
        "repository.owner",
        "repository.archetype",
        "docs.site_dir",
    }


def test_a_source_table_is_refused(tmp_path: Path) -> None:
    root = write_config(
        tmp_path,
        """
schema_version = 1

[source]
location = "x"

[repository]
name = "demo"
owner = "rn-forge"
archetype = "python-app"
""",
    )
    with pytest.raises(AppException) as caught:
        ConfigManager().load(root)
    assert "source" in caught.value.message


def test_load_raises_an_older_schema_for_upgrade(tmp_path: Path) -> None:
    root = write_config(
        tmp_path,
        """
schema_version = 0

[repository]
name = "demo"
owner = "rn-forge"
archetype = "python-app"
""",
    )
    config = ConfigManager().load(root, allow_schema_upgrade=True)
    assert config.document.schema_version == SCHEMA_VERSION
    assert "schema_version" in config.document.model_fields_set


def _archetype_config(root: Path, archetype: str, table: str) -> Path:
    return write_config(
        root,
        f"""
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "{archetype}"
{table}""",
    )


def test_the_archetypes_model_validates_its_table(tmp_path: Path) -> None:
    root = _archetype_config(
        tmp_path, ArchetypeName.PYTHON_WEB_APP, '\n[archetype]\nfrontend = "react"\n'
    )

    config = ConfigManager().load(root)

    assert type(config.settings) is WebAppSettings
    assert config.settings.frontend == "react"


def test_a_missing_table_gets_the_models_defaults(tmp_path: Path) -> None:
    config = ConfigManager().load(
        _archetype_config(tmp_path, ArchetypeName.PYTHON_WEB_APP, "")
    )

    assert config.settings.api_dir == "apps/api"
    assert config.settings.model_fields_set == set()


def test_a_key_of_another_archetype_is_unknown(tmp_path: Path) -> None:
    root = _archetype_config(
        tmp_path, ArchetypeName.PYTHON_LIB, '\n[archetype]\napi_dir = "x"\n'
    )

    with pytest.raises(AppException, match=r"archetype\.api_dir"):
        ConfigManager().load(root)


def test_an_old_named_table_loads(tmp_path: Path) -> None:
    root = _archetype_config(
        tmp_path, ArchetypeName.PYTHON_LIB, "\n[archetype.python-lib]\npackages = []\n"
    )

    assert isinstance(ConfigManager().load(root).settings, LibSettings)


def test_a_flat_flag_overrides_an_old_start_file() -> None:
    repository = {**FLAGS["repository"], "archetype": ArchetypeName.PYTHON_WEB_APP}
    flags = {"repository": repository, "archetype": {"backend": "django"}}
    start = {
        "repository": repository,
        "archetype": {ArchetypeName.PYTHON_WEB_APP: {"backend": "fastapi"}},
    }

    config = ConfigManager().resolve(flags=flags, start=start)

    assert config.settings.backend == "django"


def test_load_reads_the_committed_config(tmp_path: Path) -> None:
    root = write_config(
        tmp_path,
        f'schema_version = {SCHEMA_VERSION}\n\n[repository]\nname = "demo"\n'
        f'owner = "rn-forge"\narchetype = "{ArchetypeName.PYTHON_APP}"\n',
    )

    assert load(root).name == "demo"


def _extra_refs_config(root: Path, archetype: str, *verbs: str) -> Path:
    tables = ""
    for key, value in archetypes.load(archetype).fixed.items():
        section, name = key.rsplit(".", 1)
        tables += f"\n[{section}]\n{name} = {str(value).lower()}\n"
    entries = "".join(f'"{verb}" = ["docs:build"]\n' for verb in verbs)
    return _archetype_config(
        root, archetype, f"{tables}\n[tasks.extra_refs]\n{entries}"
    )


def _archetype_verbs() -> list[tuple[str, str]]:
    cases: list[tuple[str, str]] = []
    for archetype in archetypes.shipped():
        repository = {**FLAGS["repository"], "archetype": archetype}
        flags: dict[str, object] = {"repository": repository}
        for key, value in archetypes.load(archetype).fixed.items():
            section, name = key.rsplit(".", 1)
            flags[section] = {name: value}
        config = ConfigManager().resolve(flags=flags)
        cases += [(archetype, verb) for verb in root_verbs(config) if verb != "dev"]
    return cases


@pytest.mark.parametrize(
    "verb", [verb for verb in ROOT_VERBS if verb not in DOCS_SITE_VERBS]
)
def test_extra_refs_for_a_command_the_archetype_lacks_is_refused(
    tmp_path: Path, verb: str
) -> None:
    root = _extra_refs_config(tmp_path, ArchetypeName.DOCS_SITE, verb)

    with pytest.raises(AppException) as caught:
        ConfigManager().load(root)

    assert caught.value.message == (
        f".rn-forge/kiln/config.toml: tasks.extra_refs.{verb} — a docs-site has "
        f"no `{verb}` command; it has {', '.join(DOCS_SITE_VERBS)}"
    )


@pytest.mark.parametrize(("archetype", "verb"), _archetype_verbs())
def test_extra_refs_for_each_command_an_archetype_has_is_accepted(
    tmp_path: Path, archetype: str, verb: str
) -> None:
    config = ConfigManager().load(_extra_refs_config(tmp_path, archetype, verb))

    assert config.to_document()["tasks"]["extra_refs"] == {verb: ["docs:build"]}


def test_extra_refs_for_dev_stays_refused(tmp_path: Path) -> None:
    root = _extra_refs_config(tmp_path, ArchetypeName.PYTHON_WEB_APP, "dev")

    with pytest.raises(AppException, match=r"tasks\.extra_refs\.dev") as caught:
        ConfigManager().load(root)

    taken = caught.value.message.split("root verbs (")[1].split(")")[0]
    assert "dev" not in taken.split(", ")


def test_every_wrong_extra_refs_key_is_named_at_once(tmp_path: Path) -> None:
    root = _extra_refs_config(tmp_path, ArchetypeName.DOCS_SITE, "typecheck", "test")

    with pytest.raises(AppException) as caught:
        ConfigManager().load(root)

    assert "tasks.extra_refs.typecheck" in caught.value.message
    assert "tasks.extra_refs.test " in caught.value.message
