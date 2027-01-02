"""`job_needs` is the one place the config-dependent `needs` lists are computed."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.modules.cicd.artifacts import job_needs
from tests.modules.cicd import workflows
from tests.modules.cicd.support import (
    _root,
    _rendered,
    _sonar_root,
    _with_ci,
)
from tests.modules.cicd.test_umbrella import _umbrella_root
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

_JOBS = '\n[[ci.jobs]]\nname = "golden"\nuses = "./.github/workflows/golden.yml"\n'


def _case(tmp_path: Path, name: str) -> Path:
    match name:
        case ArchetypeName.PYTHON_APP:
            return _root(tmp_path, ArchetypeName.PYTHON_APP)
        case ArchetypeName.PYTHON_LIB:
            return _root(tmp_path, ArchetypeName.PYTHON_LIB)
        case ArchetypeName.NODE_LIB:
            return _root(tmp_path, ArchetypeName.NODE_LIB)
        case ArchetypeName.DOCS_SITE:
            return _root(tmp_path, ArchetypeName.DOCS_SITE, sonar=False, release="none")
        case "web-sonar":
            return _sonar_root(tmp_path, ArchetypeName.PYTHON_WEB_APP)
        case "web-no-sonar":
            return _root(tmp_path, ArchetypeName.PYTHON_WEB_APP, sonar=False)
        case "required-jobs":
            return _with_ci(_root(tmp_path, ArchetypeName.PYTHON_APP), _JOBS)
        case _:
            return _umbrella_root(
                tmp_path, ArchetypeName.PYTHON_TOOL, True, evidence=True
            )


CASES = (
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_LIB,
    ArchetypeName.NODE_LIB,
    ArchetypeName.DOCS_SITE,
    "web-sonar",
    "web-no-sonar",
    "required-jobs",
    "umbrella-evidence",
)


@pytest.mark.parametrize("name", CASES)
def test_job_needs_matches_the_rendered_workflow(tmp_path: Path, name: str) -> None:
    root = _case(tmp_path, name)
    config = load_config(root)
    expected = job_needs(config, config.ci_checks)
    rendered = workflows.jobs(_rendered(root))
    assert expected
    for job, needs in expected.items():
        assert rendered[job]["needs"] == needs


@pytest.mark.parametrize("name", CASES)
def test_no_generated_check_needs_a_declared_job(tmp_path: Path, name: str) -> None:
    root = _case(tmp_path, name)
    path = root / ".rn-forge" / "kiln" / "config.toml"
    path.write_text(
        path.read_text(encoding="utf-8")
        + '\n[[ci.jobs]]\nname = "mine"\nuses = "./.github/workflows/mine.yml"\n'
        + "after_checks = true\n",
        encoding="utf-8",
    )
    rendered = workflows.jobs(_rendered(root))
    pending = list(rendered["mine"]["needs"])
    assert pending
    seen: set[str] = set()
    while pending:
        job = pending.pop()
        assert job != "mine"
        if job not in seen:
            seen.add(job)
            needs = rendered[job].get("needs", [])
            pending += [needs] if isinstance(needs, str) else needs
