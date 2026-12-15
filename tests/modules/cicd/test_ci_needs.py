"""`job_needs` is the one place the config-dependent `needs` lists are computed."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.cicd.artifacts import job_needs
from tests.modules.cicd import workflows
from tests.modules.cicd.support import (
    _root,
    _rendered,
    _sonar_root,
    _with_ci,
)
from tests.modules.cicd.test_umbrella import _umbrella_root

_JOBS = '\n[[ci.jobs]]\nname = "golden"\nuses = "./.github/workflows/golden.yml"\n'


def _case(tmp_path: Path, name: str) -> Path:
    match name:
        case "python-app":
            return _root(tmp_path, "python-app")
        case "python-lib":
            return _root(tmp_path, "python-lib")
        case "node-lib":
            return _root(tmp_path, "node-lib")
        case "docs-site":
            return _root(tmp_path, "docs-site", sonar=False, release="none")
        case "web-sonar":
            return _sonar_root(tmp_path, "python-web-app")
        case "web-no-sonar":
            return _root(tmp_path, "python-web-app", sonar=False)
        case "docs":
            return _root(tmp_path, "python-app", profile="mkdocs")
        case "no-docs":
            return _root(tmp_path, "python-app", profile="none")
        case "required-jobs":
            return _with_ci(_root(tmp_path, "python-app"), _JOBS)
        case _:
            return _umbrella_root(tmp_path, "python-tool", True, evidence=True)


CASES = (
    "python-app",
    "python-lib",
    "node-lib",
    "docs-site",
    "web-sonar",
    "web-no-sonar",
    "docs",
    "no-docs",
    "required-jobs",
    "umbrella-evidence",
)


@pytest.mark.parametrize("name", CASES)
def test_job_needs_matches_the_rendered_workflow(tmp_path: Path, name: str) -> None:
    root = _case(tmp_path, name)
    config = KilnConfig.load(root)
    expected = job_needs(config, config.ci_checks)
    rendered = workflows.jobs(_rendered(root))
    assert expected
    for job, needs in expected.items():
        assert rendered[job]["needs"] == needs
