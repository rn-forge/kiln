"""The root task surface of a `docs-site` repository."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.tasks.config import root_verbs
from tests.conftest import write_config
from rn_forge.kiln.constants import ArchetypeName

VERBS = ["setup", "validate", "lint", "format", "build", "clean"]


def _tasks(root: Path) -> dict[str, dict[str, object]]:
    return YamlUtils.load((root / "Taskfile.yml").read_text("utf-8"))["tasks"]  # type: ignore[no-any-return]


def _steps(task: dict[str, object]) -> list[str]:
    return [str(cmd["task"]) for cmd in task["cmds"] if "task" in cmd]  # type: ignore[attr-defined, union-attr]


def test_root_verbs_for_a_docs_site_are_the_six(tmp_path: Path) -> None:
    write_config(tmp_path, ArchetypeName.DOCS_SITE, sonar=False, release="none")
    assert list(root_verbs(KilnConfig.load(tmp_path))) == VERBS


def test_root_verbs_for_a_web_app_add_dev(tmp_path: Path) -> None:
    write_config(
        tmp_path, ArchetypeName.PYTHON_WEB_APP, backend="fastapi", frontend="angular"
    )
    assert root_verbs(KilnConfig.load(tmp_path))[-1] == "dev"
    assert "typecheck" in root_verbs(KilnConfig.load(tmp_path))


def test_a_docs_site_taskfile_has_only_the_six_verbs(
    rendered: Callable[[str], Path],
) -> None:
    tasks = _tasks(rendered(ArchetypeName.DOCS_SITE))
    assert sorted(tasks) == sorted(VERBS)


def test_a_docs_site_validate_reaches_the_gate_and_the_docs_build(
    rendered: Callable[[str], Path],
) -> None:
    tasks = _tasks(rendered(ArchetypeName.DOCS_SITE))
    assert _steps(tasks["validate"]) == [
        "workspace:banner",
        "lint",
        "workspace:banner",
        "docs:build",
    ]
    assert _steps(tasks["lint"])[1::2] == [
        "quality:lint:markdown",
        "quality:lint:toml",
        "quality:lint:yaml",
        "kiln:doctor",
        "ci:lint:workflows",
    ]
    assert _steps(tasks["build"]) == ["docs:build"]
    assert _steps(tasks["setup"]) == ["python:install"]
    assert _steps(tasks["format"]) == [
        "quality:format:markdown",
        "quality:format:toml",
        "quality:format:yaml",
    ]
