"""The `umbrella` job and the umbrella release."""

from __future__ import annotations
import os
import re
import subprocess
import pytest
from pathlib import Path
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import YamlUtils
from tests.modules.cicd.support import (
    ARCHETYPES,
    SETUP_ACTION,
    _ci_jobs,
    _ci_tasks_text_of,
    _rendered,
    _root,
    _sonar_root,
)
from rn_forge.kiln.constants import ArchetypeName


UMBRELLA_ARCHETYPES = (
    *ARCHETYPES,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
)


UMBRELLA_IF = (
    "${{ !cancelled() && needs.checks-ok.result == 'success' && "
    "needs.release.result != 'failure' && github.event_name == 'push' && "
    "github.ref == 'refs/heads/main' }}"
)


def _umbrella_root(
    tmp_path: Path, archetype: str, on: bool, evidence: bool = False
) -> Path:
    root = _sonar_root(tmp_path, archetype)
    if on:
        config = root / ".rn-forge" / "kiln" / "config.toml"
        extra = "release-evidence = true\n" if evidence else ""
        config.write_text(
            config.read_text(encoding="utf-8")
            + f"\n[ci.checks]\numbrella-release = true\n{extra}",
            encoding="utf-8",
        )
    return root


def _umbrella_files(
    root: Path,
) -> tuple[dict[str, dict[str, object]], dict[str, object]]:
    jobs = _ci_jobs(root)
    return jobs, _ci_tasks_text_of(root)["tasks"]  # type: ignore[return-value]


@pytest.mark.parametrize("archetype", [*UMBRELLA_ARCHETYPES, ArchetypeName.NODE_LIB])
def test_off_by_default(tmp_path: Path, archetype: str) -> None:
    jobs, tasks = _umbrella_files(_umbrella_root(tmp_path, archetype, False))
    assert "umbrella" not in jobs
    assert "release:umbrella" not in tasks


@pytest.mark.parametrize("archetype", UMBRELLA_ARCHETYPES)
def test_umbrella_job_when_enabled(tmp_path: Path, archetype: str) -> None:
    jobs, tasks = _umbrella_files(_umbrella_root(tmp_path, archetype, True))
    job = jobs["umbrella"]
    assert job["needs"] == ["checks-ok", "release"]
    assert job["permissions"] == {"contents": "write"}
    assert job["concurrency"] == {"group": "release", "cancel-in-progress": False}
    steps = job["steps"]
    assert "actions/checkout" in steps[0]["uses"]  # type: ignore[index]
    assert steps[1]["uses"] == "./.github/actions/setup"  # type: ignore[index]
    assert steps[2]["run"] == "task ci:release:umbrella"  # type: ignore[index]
    assert len(steps) == 3  # type: ignore[arg-type]
    assert steps[2]["env"] == {"GH_TOKEN": "${{ github.token }}"}  # type: ignore[index]
    for name, other in jobs.items():
        if name != "umbrella":
            assert "umbrella" not in str(other.get("steps", "")), name
    assert tasks["release:umbrella"]["cmds"] == [  # type: ignore[index]
        '{{.DEVOPS}} umbrella --sha "$GITHUB_SHA"'
    ]


@pytest.mark.parametrize("archetype", UMBRELLA_ARCHETYPES)
def test_umbrella_attaches_evidence_when_both_checks_are_on(
    tmp_path: Path, archetype: str
) -> None:
    jobs, tasks = _umbrella_files(_umbrella_root(tmp_path, archetype, True, True))
    assert jobs["umbrella"]["permissions"] == {"contents": "write", "actions": "read"}
    command = tasks["release:umbrella"]["cmds"][0]  # type: ignore[index]
    assert command.endswith(" --evidence")


@pytest.mark.parametrize("archetype", UMBRELLA_ARCHETYPES)
def test_needs_a_release(tmp_path: Path, archetype: str) -> None:
    root = _umbrella_root(tmp_path, archetype, True)
    config = root / ".rn-forge" / "kiln" / "config.toml"
    text = config.read_text(encoding="utf-8")
    config.write_text(
        text + '\n[ci]\nrelease = "none"\n'
        if "[ci]" not in text
        else text.replace('release = "tag-exists"', 'release = "none"'),
        encoding="utf-8",
    )
    with pytest.raises(
        AppException,
        match=r"cicd\.render: ci\.checks\.umbrella-release needs \[ci\] release other than none",
    ):
        _rendered(root)


@pytest.mark.parametrize("archetype", UMBRELLA_ARCHETYPES)
def test_docs_only_shipped_transition(tmp_path: Path, archetype: str) -> None:
    jobs = _ci_jobs(_umbrella_root(tmp_path, archetype, True))
    assert jobs["umbrella"]["if"] == UMBRELLA_IF
    assert "release-order" not in str(jobs["umbrella"]["if"])
    if archetype == ArchetypeName.PYTHON_LIB:
        assert "release-order != '[]'" in str(jobs["release"]["if"])


@pytest.mark.parametrize("archetype", UMBRELLA_ARCHETYPES)
def test_umbrella_is_needed_by_ci_ok_only_when_enabled(
    tmp_path: Path, archetype: str
) -> None:
    on = _ci_jobs(_umbrella_root(tmp_path / "on", archetype, True))
    assert "umbrella" in on["ci-ok"]["needs"]  # type: ignore[operator]
    off = _ci_jobs(_umbrella_root(tmp_path / "off", archetype, False))
    assert "umbrella" not in off["ci-ok"]["needs"]  # type: ignore[operator]


def test_node_lib_off_by_default(tmp_path: Path) -> None:
    jobs, tasks = _umbrella_files(
        _umbrella_root(tmp_path, ArchetypeName.NODE_LIB, False)
    )
    assert "umbrella" not in jobs
    assert "release:umbrella" not in tasks


def test_node_lib_on(tmp_path: Path) -> None:
    jobs, tasks = _umbrella_files(
        _umbrella_root(tmp_path, ArchetypeName.NODE_LIB, True)
    )
    job = jobs["umbrella"]
    assert job["needs"] == ["checks-ok", "release"]
    assert job["if"] == UMBRELLA_IF
    assert job["permissions"] == {"contents": "write"}
    assert job["concurrency"] == {"group": "release", "cancel-in-progress": False}
    steps = job["steps"]
    assert steps[2]["run"] == "task ci:release:umbrella"  # type: ignore[index]
    assert len(steps) == 3  # type: ignore[arg-type]
    for name, other in jobs.items():
        if name != "umbrella":
            assert "umbrella" not in str(other.get("steps", "")), name
    assert "umbrella" in jobs["ci-ok"]["needs"]  # type: ignore[operator]
    assert "release:umbrella" in tasks
    # `released` mode is the docs-only push: `release` still succeeds, its tag
    # output is empty, and `umbrella` (which needs `release`, not
    # `verify-release`) runs on `release.result != 'failure'`.
    release_steps = str(jobs["release"]["steps"])
    assert "steps.state.outputs.mode == 'released'" in release_steps
    assert "verify-release" not in job["needs"]  # type: ignore[operator]


EVERY_ARCHETYPE = (
    *UMBRELLA_ARCHETYPES,
    ArchetypeName.NODE_LIB,
    ArchetypeName.DOCS_SITE,
)
PYTHON_SETUP = tuple(a for a in EVERY_ARCHETYPE if a != ArchetypeName.NODE_LIB)


def _setup_action(tmp_path: Path, archetype: str) -> str:
    if archetype == ArchetypeName.DOCS_SITE:
        root = _root(tmp_path, archetype, sonar=False, release="none")
    else:
        root = _sonar_root(tmp_path, archetype)
    return _rendered(root)[SETUP_ACTION]


def _setup_steps(text: str) -> list[dict[str, object]]:
    return YamlUtils.load(text)["runs"]["steps"]  # type: ignore[index]


def _version_step(steps: list[dict[str, object]]) -> dict[str, object]:
    return next(step for step in steps if step.get("id") == "python")


@pytest.mark.parametrize("archetype", EVERY_ARCHETYPE)
def test_the_setup_action_names_no_python_version(
    tmp_path: Path, archetype: str
) -> None:
    assert not re.search(r'python-version: "?\d', _setup_action(tmp_path, archetype))


@pytest.mark.parametrize("archetype", PYTHON_SETUP)
def test_the_setup_action_gives_uv_the_repository_s_version(
    tmp_path: Path, archetype: str
) -> None:
    steps = _setup_steps(_setup_action(tmp_path, archetype))
    uv = next(
        step
        for step in steps
        if str(step.get("uses", "")).startswith("astral-sh/setup-uv")
    )

    assert uv["with"]["python-version"] == "${{ steps.python.outputs.version }}"  # type: ignore[index]
    assert steps.index(_version_step(steps)) < steps.index(uv)


@pytest.mark.parametrize(
    ("text", "version"),
    [
        ("3.14\n", "3.14"),
        ("3.15.2", "3.15.2"),
        ("# ours\n\n  3.15  # new\n3.14\n", "3.15"),
    ],
)
def test_the_version_step_reads_the_file_as_uv_does(
    tmp_path: Path, text: str, version: str
) -> None:
    steps = _setup_steps(_setup_action(tmp_path / "repo", ArchetypeName.PYTHON_TOOL))
    run = str(_version_step(steps)["run"])
    (tmp_path / ".python-version").write_text(text, encoding="utf-8")
    output = tmp_path / "output"

    subprocess.run(
        ["bash", "-eo", "pipefail", "-c", run],
        cwd=tmp_path,
        env={**os.environ, "GITHUB_OUTPUT": str(output)},
        check=True,
    )

    assert output.read_text(encoding="utf-8") == f"version={version}\n"
