"""Each Python `test` leg uploads its coverage; `sonar` combines it."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.core.pins import load_pins

from tests.conftest import write_config
from tests.modules.cicd.support import _ci_jobs, _rendered, _root, _web_root

PYTHON = [
    ArchetypeName.PYTHON_LIB,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
]
CI = ".github/workflows/ci.yml"
SONAR = ".github/workflows/_sonar.yml"


def _make(tmp_path: Path, archetype: str, override: str | None = None) -> Path:
    if archetype in (ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP):
        extra = (
            'frontend = "angular"' if archetype == ArchetypeName.PYTHON_WEB_APP else ""
        )
        root = _web_root(tmp_path, archetype, extra)
    else:
        root = _root(tmp_path, archetype)
    if override is not None:
        config = root / ".rn-forge" / "kiln" / "config.toml"
        config.write_text(
            config.read_text(encoding="utf-8")
            + f'\n[tasks]\n[tasks.command_overrides]\n"{override}" = "echo hi"\n',
            encoding="utf-8",
        )
    return root


def _sonar_steps(root: Path) -> dict[str, dict]:
    steps = YamlUtils.load(_rendered(root)[SONAR])["jobs"]["sonar"]["steps"]
    return {step["name"]: step for step in steps}


@pytest.mark.parametrize("archetype", PYTHON)
def test_each_test_leg_uploads_its_coverage(tmp_path: Path, archetype: str) -> None:
    steps = _ci_jobs(_make(tmp_path, archetype))["test"]["steps"]  # type: ignore[index]
    names = [step.get("name") for step in steps]
    assert names[-2:] == ["Upload the check marker", "Upload the coverage"]
    pin = load_pins()["upload-artifact"]
    upload = steps[-1]
    assert upload["uses"].startswith(f"actions/upload-artifact@{pin['sha']}")
    assert upload["with"] == {
        "name": "coverage-${{ matrix.name }}",
        "path": ".coverage.*",
        "include-hidden-files": True,
        "if-no-files-found": "error",
        "retention-days": 1,
    }


@pytest.mark.parametrize("archetype", PYTHON)
def test_sonar_receives_the_selected_packages(tmp_path: Path, archetype: str) -> None:
    root = _make(tmp_path, archetype)
    job = YamlUtils.load(_rendered(root)[CI])["jobs"]["sonar"]
    assert job["with"] == {"packages": "${{ needs.plan.outputs.packages }}"}


@pytest.mark.parametrize("archetype", PYTHON)
def test_sonar_workflow_combines_instead_of_retesting(
    tmp_path: Path, archetype: str
) -> None:
    root = _make(tmp_path / "reuse", archetype)
    workflow = YamlUtils.load(_rendered(root)[SONAR])
    packages = workflow["on"]["workflow_call"]["inputs"]["packages"]
    assert packages["type"] == "string"
    assert packages["required"] is True
    steps = _sonar_steps(root)
    old = _sonar_steps(_make(tmp_path / "old", archetype, "python:test:coverage"))
    names = list(steps)
    old_names = list(old)
    assert old_names[old_names.index("Test with coverage")] == "Test with coverage"
    expected = copy.copy(old_names)
    at = expected.index("Test with coverage")
    expected[at : at + 1] = [
        "Download the coverage",
        "Cover the packages no job measured, and combine",
    ]
    assert names == expected
    pin = load_pins()["download-artifact"]
    download = steps["Download the coverage"]
    assert download["uses"].startswith(f"actions/download-artifact@{pin['sha']}")
    assert download["with"] == {
        "pattern": "coverage-*",
        "merge-multiple": True,
        "path": ".",
    }
    combine = steps["Cover the packages no job measured, and combine"]
    assert combine["run"] == "task ci:sonar:coverage"
    assert combine["env"] == {"SELECTED": "${{ inputs.packages }}"}
    assert all(s.get("run") != "task test:coverage" for s in steps.values())
    for name in names:
        if name in old and name != "Test with coverage":
            assert steps[name] == old[name]


@pytest.mark.parametrize("key", ["python:test:coverage", "python:test"])
@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB]
)
def test_a_test_override_turns_coverage_reuse_off(
    tmp_path: Path, archetype: str, key: str
) -> None:
    root = _make(tmp_path, archetype, key)
    steps = _ci_jobs(root)["test"]["steps"]  # type: ignore[index]
    assert "Upload the coverage" not in [s.get("name") for s in steps]
    assert "with" not in YamlUtils.load(_rendered(root)[CI])["jobs"]["sonar"]
    workflow = YamlUtils.load(_rendered(root)[SONAR])
    assert "inputs" not in workflow["on"]["workflow_call"]
    assert "task test:coverage" in _rendered(root)[SONAR]
    from tests.modules.cicd.support import _ci_tasks_text_of

    assert "sonar:coverage" not in _ci_tasks_text_of(root)["tasks"]  # type: ignore[operator]


def test_node_lib_and_docs_site_render_no_coverage_reuse(tmp_path: Path) -> None:
    node = _root(tmp_path / "node", ArchetypeName.NODE_LIB)
    rendered = _rendered(node)
    assert "coverage-${{" not in rendered[CI]
    assert "task ci:sonar:test" in rendered[SONAR]
    docs = write_config(
        tmp_path / "docs", ArchetypeName.DOCS_SITE, name="demo", sonar=False
    )
    assert "sonar" not in YamlUtils.load(_rendered(docs)[CI])["jobs"]
