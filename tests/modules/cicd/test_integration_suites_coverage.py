"""The `integration` and `suites` jobs upload their coverage; `sonar` combines it."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.core.pins import load_pins

from tests.modules.cicd.support import _ci_jobs, _rendered
from tests.modules.cicd.support import _make
from tests.modules.cicd.test_sonar_coverage import CI, PYTHON, SONAR

INTEGRATION = ".github/workflows/_integration.yml"
UPLOAD = "Upload the coverage"


def _fields(name: str) -> dict[str, object]:
    return {
        "name": name,
        "path": ".coverage.*",
        "include-hidden-files": True,
        "if-no-files-found": "error",
        "retention-days": 1,
    }


def _integration_steps(root: Path) -> list[dict]:
    workflow = YamlUtils.load(_rendered(root)[INTEGRATION])
    return workflow["jobs"]["integration"]["steps"]


def _step(steps: list[dict], name: str) -> dict:
    return next(step for step in steps if step.get("name") == name)


@pytest.mark.parametrize("archetype", PYTHON)
def test_integration_uploads_its_coverage(tmp_path: Path, archetype: str) -> None:
    steps = _integration_steps(_make(tmp_path, archetype))
    names = [step.get("name") for step in steps]
    assert names[-4:] == [
        "Test against the declared services",
        UPLOAD,
        "Record the check",
        "Upload the check marker",
    ]
    upload = _step(steps, UPLOAD)
    pin = load_pins()["upload-artifact"]
    assert upload["uses"].startswith(f"actions/upload-artifact@{pin['sha']}")
    assert upload["with"] == _fields("coverage-${{ matrix.name }}-integration")


@pytest.mark.parametrize("archetype", PYTHON)
def test_each_suite_uploads_its_coverage(tmp_path: Path, archetype: str) -> None:
    steps = _ci_jobs(_make(tmp_path, archetype))["suites"]["steps"]  # type: ignore[index]
    names = [step.get("name") for step in steps]
    at = names.index("Run the suite")
    assert steps[at]["env"] == {
        "SUITE_ARGS": "${{ matrix.args }}",
        "SUITE_NAME": "${{ matrix.name }}",
    }
    assert names[at + 1] == UPLOAD
    pin = load_pins()["upload-artifact"]
    assert steps[at + 1]["uses"].startswith(f"actions/upload-artifact@{pin['sha']}")
    assert steps[at + 1]["with"] == _fields("coverage-suite-${{ matrix.name }}")


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB]
)
def test_an_override_turns_the_new_uploads_off(tmp_path: Path, archetype: str) -> None:
    root = _make(tmp_path, archetype, "python:test:coverage")
    steps = _integration_steps(root)
    names = [step.get("name") for step in steps]
    assert UPLOAD not in names
    assert names[-3:] == [
        "Test against the declared services",
        "Record the check",
        "Upload the check marker",
    ]
    suites = _ci_jobs(root)["suites"]["steps"]  # type: ignore[index]
    assert UPLOAD not in [step.get("name") for step in suites]
    assert _step(suites, "Run the suite")["env"] == {"SUITE_ARGS": "${{ matrix.args }}"}


@pytest.mark.parametrize("archetype", PYTHON)
def test_sonar_waits_for_both_and_downloads_every_coverage_artifact(
    tmp_path: Path, archetype: str
) -> None:
    root = _make(tmp_path, archetype)
    needs = YamlUtils.load(_rendered(root)[CI])["jobs"]["sonar"]["needs"]
    assert {"integration", "suites"} <= set(needs)
    steps = YamlUtils.load(_rendered(root)[SONAR])["jobs"]["sonar"]["steps"]
    patterns = [s["with"].get("pattern") for s in steps if "with" in s]
    assert "coverage-*" in patterns
