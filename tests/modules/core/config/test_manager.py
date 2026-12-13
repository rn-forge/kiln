"""The config manager."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils
from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.lang.models import ModelValidationError

from rn_forge.kiln import archetypes
from rn_forge.kiln.modules.core.config import manager as manager_module
from rn_forge.kiln.modules.core.config.catalog import set_paths
from rn_forge.kiln.modules.core.config.manager import ConfigManager
from rn_forge.kiln.modules.core.config.schema import SCHEMA_VERSION

FLAGS = {"repository": {"name": "demo", "owner": "rn-forge", "archetype": "python-app"}}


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
profile = 3
""",
    )
    with pytest.raises(ModelValidationError) as caught:
        ConfigManager().load(root)
    kinds = {error.path: error.kind for error in caught.value.errors}
    assert kinds["repository.name"] == "missing"
    assert kinds["repository.archtype"] == "extra_forbidden"
    assert kinds["docs.profile"] == "literal_error"
    assert "docs.profile" in caught.value.message


def test_a_starting_file_is_merged_under_the_flags_and_lists_replace(
    tmp_path: Path,
) -> None:
    layer = write_layer(
        tmp_path / "profile" / "config.toml",
        {
            "docs": {"profile": "mkdocs", "site_dir": "public"},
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
    assert document["docs"] == {
        "profile": "mkdocs",
        "site_dir": "site",
        "external_url": "",
    }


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
    ("archetype", "lifecycle"), [("python-tool", True), ("python-app", False)]
)
def test_new_python_tool_writes_lifecycle_true(archetype: str, lifecycle: bool) -> None:
    resolution = ConfigManager().resolve(
        flags={
            "repository": {"name": "demo", "owner": "rn-forge", "archetype": archetype}
        }
    )
    assert resolution.document.repository.lifecycle is lifecycle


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
        "repository": {"name": "demo", "owner": "rn-forge", "archetype": "python-app"},
        "docs": {"profile": "mkdocs"},
    }

    resolution = ConfigManager().resolve(flags=flags)

    assert set_paths(resolution.document) == {
        "schema_version",
        "repository.name",
        "repository.owner",
        "repository.archetype",
        "docs.profile",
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
