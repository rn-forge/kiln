"""A command override reaches the rendered task file as one quoted scalar."""

from __future__ import annotations
import re
from pathlib import Path
import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.tasks import TASKS, artifacts
from tests.conftest import requires
from tests.modules.tasks.support import _load, _root, _run_task
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

TEMPLATES = Path(artifacts.__file__).parent / "templates" / "tasks"


def _apply_override(tmp_path: Path, text: str) -> Path:
    root = _root(
        tmp_path,
        ArchetypeName.PYTHON_TOOL,
        extra=f'\n[tasks]\n[tasks.command_overrides]\n"workspace:clean" = {_toml(text)}\n',
    )
    cycle.apply(root)
    return root


def _toml(text: str) -> str:
    return "'''" + text + "'''"


@requires("task")
def test_an_override_with_a_colon_runs_as_one_command(tmp_path: Path) -> None:
    root = _apply_override(tmp_path, 'echo "a: b"')
    assert _load(root, "tasks/workspace.yml")["tasks"]["clean"]["cmds"] == [
        'echo "a: b"'
    ]
    result = _run_task(root, "clean", "--yes")
    assert result.returncode == 0
    assert "a: b" in result.stdout


@pytest.mark.parametrize(
    "text",
    [
        "echo a: b",
        "- echo x",
        "# not a command",
        "{{.X}} run",
        "echo \"q\" 'r' \\ s",
        "echo >&2 x",
        "echo café",
    ],
)
def test_an_override_round_trips_through_yaml(tmp_path: Path, text: str) -> None:
    root = _apply_override(tmp_path, text)
    assert _load(root, "tasks/workspace.yml")["tasks"]["clean"]["cmds"] == [text]


def test_every_overridable_task_is_used_by_a_template_and_no_other_is() -> None:
    used = {
        name
        for path in TEMPLATES.glob("**/*.j2")
        for name in re.findall(r'override(?:s\.get)?\("([^"]+)"\)', path.read_text())
    }
    assert used == set(artifacts.OVERRIDABLE)


RETIRED_KEYS = [
    "docs:structure",
    "docs:lint",
    "docs:lint:site",
    "docs:lint:structure",
    "docs:lint:generate",
    "quality:lint:docs",
    "quality:lint:docs-structure",
    "quality:lint:docs-generate",
    "quality:lint:generated",
    "quality:lint:rn-forge-deps",
    "quality:lint:task-layout",
    "quality:lint:ci-entrypoint",
    "quality:lint:ci-pins",
    "quality:lint:ci-hooks",
    "quality:lint:workflows",
    "ci:lint:entrypoint",
    "ci:lint:pins",
    "ci:lint:hooks",
    "kiln:doctor",
]


@pytest.mark.parametrize("key", RETIRED_KEYS)
def test_a_retired_override_key_is_refused(tmp_path: Path, key: str) -> None:
    root = _root(
        tmp_path,
        extra=f'\n[tasks]\n[tasks.command_overrides]\n"{key}" = "echo hi"\n',
    )
    with pytest.raises(AppException, match=re.escape(key)):
        TASKS.artifacts(load_config(root), root)


def _serve(tmp_path: Path, extra: str) -> dict:
    root = _root(tmp_path, extra=extra)
    cycle.apply(root)
    return _load(root, "tasks/docs.yml")["tasks"]["serve"]


def test_docs_serve_listens_on_the_configured_port(tmp_path: Path) -> None:
    serve = _serve(tmp_path, "port = 8090")
    assert serve["cmds"][0].endswith("-a 127.0.0.1:8090")
    assert "http://127.0.0.1:8090" in serve["desc"]


def test_an_overridden_docs_serve_names_no_address(tmp_path: Path) -> None:
    serve = _serve(
        tmp_path, '\n[tasks]\n[tasks.command_overrides]\n"docs:serve" = "echo hi"\n'
    )
    assert serve["cmds"] == ["echo hi"]
    assert "127.0.0.1" not in serve["desc"]
