"""`kiln new`: flags, previews, config layers and pins.

The end-to-end tests that run `uv init` through the python scaffold are slow;
`tests/modules/python/test_scaffold.py` marks none of its own `uv init` tests
either, so none are marked here.
"""

from __future__ import annotations
from rn_forge.kiln.config import part
from rn_forge.kiln.modules.node.config import WebPart
from rn_forge.kiln.modules.python.config import ApiPart
import json
import pytest
import re
import tomllib
from pathlib import Path
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console
from rn_forge.kiln import archetypes, checks
from rn_forge.kiln.commands.choices import FLAG_NAMES, flag_layer
from rn_forge.kiln.commands.new import new, resolve_config
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.composition.registry import builtin
from tests.conftest import new_repo, requires
from typing import Any
from tests.commands.new_support import _last_json
from rn_forge.kiln.constants import ArchetypeName


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`kiln new` stages beneath the current directory; keep that out of the repo."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _reset_console_mode() -> Any:
    yield
    console.set_mode(OutputMode.PLAIN)


def test_flags_match_module_union() -> None:
    """`new`'s config-setting flags are exactly backed by a registered module's `Option`.

    `framework`/`frontend` join both the signature and this set once
    a module that declares them is registered — see `FLAG_NAMES` in commands/choices.py
    comment.
    """
    union = {option.flag for module in builtin().modules for option in module.options()}
    assert set(FLAG_NAMES) == union


def test_preview_without_yes_writes_nothing(tmp_path: Path) -> None:
    directory = tmp_path / "preview"
    new_repo(directory, archetype=ArchetypeName.PYTHON_APP)
    assert not (directory / ".rn-forge").exists()


def test_preview_json_lists_artifacts_without_writing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = tmp_path / "preview"
    new_repo(directory, archetype=ArchetypeName.PYTHON_APP, json=True)
    payload = _last_json(capsys)
    assert payload["root"] == str(directory.resolve())
    assert len(payload["artifacts"]) > 0
    assert all(
        row["action"] in ("create", "insert", "skip") for row in payload["artifacts"]
    )
    assert not (directory / ".rn-forge").exists()


def test_nonempty_directory_is_refused_and_writes_nothing(
    tmp_path: Path,
) -> None:
    directory = tmp_path / "full"
    directory.mkdir()
    (directory / "x").write_text("x", encoding="utf-8")

    with pytest.raises(AppException, match=str(directory)):
        new_repo(directory, archetype=ArchetypeName.PYTHON_APP, yes=True)
    assert not (directory / ".rn-forge").exists()


def test_untested_flag_value_is_refused_without_allow_untested() -> None:
    manifest = archetypes.Archetype.parse(
        tomllib.loads(
            """
            name = "python-app"
            description = "fixture"
            modules = ["core"]
            layout = "single"
            stack = ["python"]
            python_product = true
            frontend = false
            releases = ["tag-exists", "none"]
            forbidden_tools = []
            required_validate = []

            [dependencies]
            required = []
            allowed = []

            [untested]
            backend = ["django"]
            """
        ),
        source="fixture",
    )

    with pytest.raises(AppException, match="--backend"):
        flag_layer(
            archetype=ArchetypeName.PYTHON_APP,
            backend="django",
            manifest=manifest,
            allow_untested=False,
        )

    flags = flag_layer(
        archetype=ArchetypeName.PYTHON_APP,
        backend="django",
        manifest=manifest,
        allow_untested=True,
    )
    assert flags["archetype"]["backend"] == "django"


@pytest.mark.parametrize("value", [None, ""])
def test_missing_archetype_is_refused(tmp_path: Path, value: str | None) -> None:
    kwargs: dict[str, Any] = {}
    if value is not None:
        kwargs["archetype"] = value
    with pytest.raises(AppException, match="--archetype"):
        new_repo(tmp_path / "repo", **kwargs)


@pytest.mark.parametrize(
    ("match", "kwargs"),
    [
        pytest.param(
            "backend",
            {"archetype": ArchetypeName.PYTHON_APP, "backend": "fastapi"},
            id="backend-on-a-non-web-archetype",
        ),
        pytest.param(
            "frontend",
            {
                "archetype": ArchetypeName.PYTHON_WEB_API,
                "backend": "fastapi",
                "frontend": "angular",
                "allow_untested": True,
            },
            id="frontend-on-python-web-api",
        ),
        pytest.param(
            "frontend",
            {"archetype": ArchetypeName.PYTHON_APP, "frontend": "angular"},
            id="frontend-on-a-non-web-archetype",
        ),
        pytest.param(
            "backend",
            {
                "archetype": ArchetypeName.PYTHON_WEB_API,
                "backend": "spring-boot",
                "allow_untested": True,
            },
            id="unsupported-backend",
        ),
    ],
)
def test_a_refused_selector_is_rejected_before_writing(
    tmp_path: Path, match: str, kwargs: dict[str, Any]
) -> None:
    directory = tmp_path / "repo"
    with pytest.raises(AppException, match=match):
        new_repo(directory, **kwargs)
    assert not directory.exists() or not any(directory.iterdir())


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP]
)
def test_web_defaults_select_fastapi(archetype: str) -> None:
    manifest = archetypes.load(archetype)
    flags = flag_layer(
        archetype=archetype,
        manifest=manifest,
        allow_untested=True,
    )
    flags["repository"]["name"] = "demo"
    flags["repository"]["owner"] = "rn-forge"
    resolved = ConfigManager().resolve(flags=flags)
    api = part(resolved, ApiPart)
    web = part(resolved, WebPart)
    assert api is not None
    assert api.backend == "fastapi"
    assert (web.frontend if web else None) == (
        "angular" if archetype == ArchetypeName.PYTHON_WEB_APP else None
    )


@pytest.mark.parametrize(
    ("archetype", "selector", "value"),
    [
        (ArchetypeName.PYTHON_WEB_API, "backend", "django"),
        (ArchetypeName.PYTHON_WEB_APP, "frontend", "svelte"),
    ],
)
def test_explicit_selectors_override_web_defaults(
    archetype: str, selector: str, value: str
) -> None:
    manifest = archetypes.load(archetype)
    flags = flag_layer(
        archetype=archetype,
        manifest=manifest,
        allow_untested=True,
        **{selector: value},
    )
    flags["repository"]["name"] = "demo"
    flags["repository"]["owner"] = "rn-forge"
    resolved = ConfigManager().resolve(flags=flags)
    assert getattr(resolved.settings, selector) == value


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP]
)
def test_django_remains_untested_for_both_web_archetypes(
    tmp_path: Path, archetype: str
) -> None:
    with pytest.raises(AppException, match="django"):
        new_repo(
            tmp_path / "demo",
            archetype=archetype,
            backend="django",
            yes=True,
        )
    assert not (tmp_path / "demo").exists()


@requires("uv")
def test_yes_creates_and_passes_every_check(tmp_path: Path) -> None:
    """The slow path: `uv init` through the python scaffold, then a full apply."""
    directory = tmp_path / "demo"
    new_repo(directory, archetype=ArchetypeName.PYTHON_TOOL, yes=True)

    assert (directory / ".rn-forge" / "kiln" / "config.toml").is_file()
    assert (directory / "pyproject.toml").is_file()
    assert checks.run(directory) == []


def test_yes_json_artifacts_actions_only_create_insert_or_skip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = tmp_path / "demo-json"
    new_repo(directory, archetype=ArchetypeName.PYTHON_TOOL, yes=True, json=True)
    payload = _last_json(capsys)
    assert payload["root"] == str(directory.resolve())
    assert len(payload["artifacts"]) > 0
    assert all(
        row["action"] in ("create", "insert", "skip") for row in payload["artifacts"]
    )


def test_config_layer_merges_beneath_flags(tmp_path: Path) -> None:
    layer_dir = tmp_path / "layer"
    layer_dir.mkdir()
    (layer_dir / "config.toml").write_text("[ci]\nsonar = false\n", encoding="utf-8")

    directory = tmp_path / "demo-layered"
    new_repo(
        directory,
        archetype=ArchetypeName.PYTHON_TOOL,
        config=str(layer_dir),
        yes=True,
    )

    written = tomllib.loads(
        (directory / ".rn-forge" / "kiln" / "config.toml").read_text(encoding="utf-8")
    )
    assert written["ci"]["sonar"] is False


def test_new_refuses_a_circle_in_extra_refs(tmp_path: Path) -> None:
    layer_dir = tmp_path / "layer"
    layer_dir.mkdir()
    (layer_dir / "config.toml").write_text(
        '[tasks]\nextra_refs = { lint = ["validate"] }\n', encoding="utf-8"
    )
    directory = tmp_path / "demo-circle"

    with pytest.raises(AppException):
        new_repo(
            directory,
            archetype=ArchetypeName.PYTHON_TOOL,
            config=str(layer_dir),
            yes=True,
        )

    assert not directory.exists()


def test_new_with_a_local_config_records_no_source(tmp_path: Path) -> None:
    layer_dir = tmp_path / "layer"
    layer_dir.mkdir()
    (layer_dir / "config.toml").write_text("[ci]\nsonar = false\n", encoding="utf-8")

    directory = tmp_path / "demo-local-layer"
    new_repo(
        directory,
        archetype=ArchetypeName.PYTHON_TOOL,
        config=str(layer_dir),
        yes=True,
    )

    text = (directory / ".rn-forge" / "kiln" / "config.toml").read_text(
        encoding="utf-8"
    )
    assert "source" not in tomllib.loads(text)
    assert str(tmp_path) not in text


def test_new_pins_kiln(tmp_path: Path, kiln_remote_sha: str) -> None:
    directory = tmp_path / "demo-pinned"
    new_repo(directory, archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    written = tomllib.loads(
        (directory / ".rn-forge" / "kiln" / "config.toml").read_text(encoding="utf-8")
    )
    assert written["kiln"] == {"ref": kiln_remote_sha, "track": archetypes.KILN_REF}


def test_a_config_layer_pin_wins(tmp_path: Path) -> None:
    layer_dir = tmp_path / "layer"
    layer_dir.mkdir()
    (layer_dir / "config.toml").write_text('[kiln]\nref = "v1.2.3"\n', encoding="utf-8")
    directory = tmp_path / "demo-layer-pin"
    new_repo(
        directory,
        archetype=ArchetypeName.PYTHON_TOOL,
        config=str(layer_dir),
        yes=True,
    )
    written = tomllib.loads(
        (directory / ".rn-forge" / "kiln" / "config.toml").read_text(encoding="utf-8")
    )
    assert written["kiln"]["ref"] == "v1.2.3"


def test_new_takes_the_name_from_config(tmp_path: Path) -> None:
    layer_dir = tmp_path / "layer"
    layer_dir.mkdir()
    (layer_dir / "config.toml").write_text(
        '[repository]\nname = "repo-name"\n', encoding="utf-8"
    )

    directory = tmp_path / "dir-name"
    new_repo(
        directory,
        archetype=ArchetypeName.PYTHON_TOOL,
        config=str(layer_dir),
        yes=True,
    )

    written = tomllib.loads(
        (directory / ".rn-forge" / "kiln" / "config.toml").read_text(encoding="utf-8")
    )
    assert written["repository"]["name"] == "repo-name"


def test_new_refuses_a_git_config(tmp_path: Path) -> None:
    with pytest.raises(AppException, match="new.config-local"):
        new_repo(
            tmp_path / "git",
            archetype=ArchetypeName.PYTHON_TOOL,
            config="git+https://example.com/x",
        )


def test_new_reads_a_local_config_and_records_nothing(tmp_path: Path) -> None:
    layer_dir = tmp_path / "layer"
    layer_dir.mkdir()
    (layer_dir / "config.toml").write_text(
        '[docs]\nsite_dir = "public"\n', encoding="utf-8"
    )
    directory = tmp_path / "demo-start"
    new_repo(
        directory,
        archetype=ArchetypeName.PYTHON_TOOL,
        config=str(layer_dir),
        yes=True,
    )
    root = directory / ".rn-forge" / "kiln"
    written = tomllib.loads((root / "config.toml").read_text(encoding="utf-8"))
    assert written["docs"]["site_dir"] == "public"
    assert "source" not in written
    state = json.loads((root / "state.json").read_text(encoding="utf-8"))
    assert "config_provenance" not in state["metadata"]


def test_new_pins_the_branch_head(tmp_path: Path, kiln_remote_sha: str) -> None:
    directory = tmp_path / "demo-head"
    new_repo(directory, archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    written = tomllib.loads(
        (directory / ".rn-forge" / "kiln" / "config.toml").read_text(encoding="utf-8")
    )
    assert written["kiln"] == {"ref": kiln_remote_sha, "track": archetypes.KILN_REF}
    taskfile = (directory / "Taskfile.yml").read_text(encoding="utf-8")
    assert f"@{kiln_remote_sha}" in taskfile


def test_the_printed_configuration_is_the_one_kiln_writes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    description = "Reads [brackets] and " + "long text " * 20
    layer = tmp_path / "layer.toml"
    layer.write_text(f'[repository]\ndescription = "{description}"\n', encoding="utf-8")
    directory = tmp_path / "demo"

    new(
        directory,
        archetype=ArchetypeName.PYTHON_APP,
        owner="rn-forge",
        config=str(layer),
        dry_run=True,
    )

    printed = capsys.readouterr().out
    toml = re.split(r"(?m)^\S+ \S+ (?:create|insert|skip)$", printed)[0]
    expected = resolve_config(
        directory.name,
        archetype=ArchetypeName.PYTHON_APP,
        backend=None,
        frontend=None,
        module=None,
        config=str(layer),
        owner="rn-forge",
        allow_untested=False,
    )
    assert tomllib.loads(toml) == expected.to_document()


def test_new_refuses_extra_refs_for_a_missing_command(tmp_path: Path) -> None:
    layer = tmp_path / "config.toml"
    layer.write_text(
        '[tasks.extra_refs]\ntypecheck = ["docs:build"]\n', encoding="utf-8"
    )
    directory = tmp_path / "demo-docs"

    with pytest.raises(AppException, match=r"tasks\.extra_refs\.typecheck"):
        new_repo(
            directory,
            archetype=ArchetypeName.DOCS_SITE,
            config=str(layer),
            yes=True,
        )

    assert not directory.exists()
    assert not (tmp_path / ".staging").exists()
