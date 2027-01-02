"""A web app's frontend tests run in a job of their own, and `sonar` reads them."""

from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path

import pytest
from pydantic import ValidationError
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.cicd.config import CiJob
from rn_forge.kiln.modules.core.pins import load_pins
from rn_forge.kiln.modules.tasks import TASKS

from tests.conftest import write_config
from tests.modules.cicd.support import (
    _ci_jobs,
    _ci_tasks_text_of,
    _make,
    _rendered,
    _sonar_root,
    _with_ci,
)

WEB_APP = ArchetypeName.PYTHON_WEB_APP
SONAR = ".github/workflows/_sonar.yml"
JOB = "test-frontend"
RUN = "task ci:test:frontend"
UPLOAD = "Upload the frontend's coverage"
DOWNLOAD = "Download the frontend's coverage"


def _steps(root: Path) -> list[dict]:
    return _ci_jobs(root)[JOB]["steps"]  # type: ignore[return-value]


def _sonar_steps(root: Path) -> list[dict]:
    return YamlUtils.load(_rendered(root)[SONAR])["jobs"]["sonar"]["steps"]


def _named(steps: list[dict], name: str) -> list[dict]:
    return [step for step in steps if step.get("name") == name]


def test_a_web_app_tests_its_frontend_once(tmp_path: Path) -> None:
    jobs = _ci_jobs(_make(tmp_path, WEB_APP))
    job = jobs[JOB]
    assert "strategy" not in job
    assert job["needs"] == ["validate", "plan"]
    assert job["if"] == jobs["test"]["if"]
    steps = job["steps"]
    assert [s.get("run") for s in steps].count(RUN) == 1  # type: ignore[attr-defined]


def test_the_barrier_waits_for_the_frontend_tests(tmp_path: Path) -> None:
    jobs = _ci_jobs(_make(tmp_path, WEB_APP))
    assert JOB in jobs["checks-ok"]["needs"]  # type: ignore[operator]
    assert JOB in jobs["sonar"]["needs"]  # type: ignore[operator]


def test_the_frontend_coverage_reaches_sonar(tmp_path: Path) -> None:
    root = _make(tmp_path, WEB_APP)
    (upload,) = _named(_steps(root), UPLOAD)
    pins = load_pins()
    assert upload["uses"].startswith(
        f"actions/upload-artifact@{pins['upload-artifact']['sha']}"
    )
    artifact = upload["with"]["name"]
    assert upload["with"] == {
        "name": "frontend-coverage",
        "path": "coverage/web/lcov.info",
        "if-no-files-found": "error",
        "retention-days": 1,
    }
    assert not fnmatch(artifact, "coverage-*")
    steps = _sonar_steps(root)
    names = [s["name"] for s in steps]
    assert names.index(DOWNLOAD) < names.index("SonarQube scan")
    (download,) = _named(steps, DOWNLOAD)
    assert download["uses"].startswith(
        f"actions/download-artifact@{pins['download-artifact']['sha']}"
    )
    assert download["with"] == {
        "pattern": artifact,
        "merge-multiple": True,
        "path": "coverage/web",
    }
    assert "coverage/web/lcov.info" in _rendered(root)["sonar-project.properties"]


def test_an_overridden_frontend_test_may_write_no_report(tmp_path: Path) -> None:
    root = _make(tmp_path, WEB_APP, "node:test")
    (upload,) = _named(_steps(root), UPLOAD)
    assert upload["with"]["if-no-files-found"] == "ignore"
    rendered = {a.path: a.content for a in TASKS.artifacts(load_config(root), root)}
    tasks = YamlUtils.load(rendered["tasks/node.yml"])["tasks"]
    (command,) = tasks["test"]["cmds"]
    assert "echo hi" in command


def test_the_frontend_is_tested_without_sonar(tmp_path: Path) -> None:
    root = _with_ci(_make(tmp_path, WEB_APP), "sonar = false\n")
    steps = _steps(root)
    assert RUN in [s.get("run") for s in steps]
    assert not _named(steps, UPLOAD)


def test_a_python_test_override_leaves_the_coverage_to_sonar(tmp_path: Path) -> None:
    root = _make(tmp_path, WEB_APP, "python:test")
    steps = _steps(root)
    assert RUN in [s.get("run") for s in steps]
    assert not _named(steps, UPLOAD)
    assert "frontend-coverage" not in _rendered(root)[SONAR]


@pytest.mark.parametrize(
    "archetype",
    [
        ArchetypeName.PYTHON_APP,
        ArchetypeName.PYTHON_TOOL,
        ArchetypeName.PYTHON_LIB,
        ArchetypeName.PYTHON_WEB_API,
        ArchetypeName.NODE_LIB,
        ArchetypeName.DOCS_SITE,
    ],
)
def test_only_a_web_app_has_a_frontend_job(tmp_path: Path, archetype: str) -> None:
    if archetype == ArchetypeName.DOCS_SITE:
        root = write_config(tmp_path, archetype, name="demo", sonar=False)
    elif archetype == ArchetypeName.NODE_LIB:
        root = _sonar_root(tmp_path, archetype)
    else:
        root = _make(tmp_path, archetype)
    assert JOB not in _ci_jobs(root)
    tasks = _ci_tasks_text_of(root)["tasks"]
    assert "test:frontend" not in tasks  # type: ignore[operator]


def test_a_declared_job_cannot_be_called_test_frontend() -> None:
    with pytest.raises(ValidationError, match="is a job kiln generates"):
        CiJob(name=JOB, uses="./.github/workflows/x.yml")


def test_the_ci_task_runs_the_frontend_tests(tmp_path: Path) -> None:
    root = _make(tmp_path, WEB_APP)
    task = _ci_tasks_text_of(root)["tasks"]["test:frontend"]  # type: ignore[index]
    assert "internal" not in task
    assert task["desc"].startswith("CI only")
    assert task["cmds"] == [{"task": ":node:test"}]
