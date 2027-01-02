"""The library workspace's release job runs inline in `ci.yml`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from tests.conftest import LIB_PACKAGES, write_config
from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln.modules.cicd import CICD
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

DEFAULT_RELEASE = {
    ArchetypeName.PYTHON_LIB: "pypi",
    ArchetypeName.NODE_LIB: "nx-dispatch",
}
ARCHETYPES = (
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
    ArchetypeName.PYTHON_LIB,
    ArchetypeName.NODE_LIB,
)
CI_YML = ".github/workflows/ci.yml"
RELEASE_YML = ".github/workflows/_release.yml"
COMMON_STEPS = [
    "Checkout",
    "Set up the toolchain",
    "Download the check markers",
    "Build releases",
    "Generate provenance",
]


def _render(
    tmp_path: Path, archetype: str, release: str | None = None
) -> dict[str, str]:
    release = release or DEFAULT_RELEASE.get(archetype, "tag-exists")
    root = tmp_path / f"{archetype}-{release}"
    write_config(
        root,
        archetype,
        name="demo",
        sonar=True,
        release=release,
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
        frontend="angular" if archetype == ArchetypeName.PYTHON_WEB_APP else None,
    )
    loaded = load_config(root)
    return {a.path: a.content for a in CICD.artifacts(loaded, root)}


def _release_job(files: dict[str, str]) -> dict[str, Any]:
    return YamlUtils.load(files[CI_YML])["jobs"]["release"]


@pytest.mark.parametrize("release", ["pypi", "tag-exists"])
def test_no_reusable_release(tmp_path: Path, release: str) -> None:
    files = _render(tmp_path, ArchetypeName.PYTHON_LIB, release)
    assert RELEASE_YML not in files
    job = _release_job(files)
    assert job["steps"]
    assert "uses" not in job


@pytest.mark.parametrize("release", ["pypi", "tag-exists"])
def test_same_steps(tmp_path: Path, release: str) -> None:
    job = _release_job(_render(tmp_path, ArchetypeName.PYTHON_LIB, release))
    pypi = release == "pypi"
    expected = [
        *COMMON_STEPS,
        *(["Attest PyPI publish"] if pypi else []),
        "Publish releases",
    ]
    assert [s["name"] for s in job["steps"]] == expected
    assert job["permissions"] == {
        "contents": "write",
        "id-token": "write",
        "attestations": "write",
    }
    if pypi:
        assert job["environment"] == "${{ inputs.testpypi && 'testpypi' || 'pypi' }}"
    else:
        assert "environment" not in job
    assert "inputs.release-order" not in str(job)
    assert "needs.plan.outputs.release-order" in str(job["steps"])


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_upload_in_top_level(tmp_path: Path, archetype: str) -> None:
    files = _render(tmp_path, archetype)
    if DEFAULT_RELEASE.get(archetype) != "pypi":
        return  # only a `release = "pypi"` upload needs the top-level workflow
    for path, text in files.items():
        if path.startswith(".github/workflows/"):
            called = "workflow_call" in YamlUtils.load(text)["on"]
            assert not (called and "task ci:release:publish" in text), path


@pytest.mark.parametrize(
    "archetype",
    [
        ArchetypeName.PYTHON_TOOL,
        ArchetypeName.PYTHON_APP,
        ArchetypeName.PYTHON_WEB_API,
        ArchetypeName.PYTHON_WEB_APP,
        ArchetypeName.NODE_LIB,
    ],
)
def test_others_unchanged(tmp_path: Path, archetype: str) -> None:
    files = _render(tmp_path, archetype)
    assert RELEASE_YML in files
    assert _release_job(files)["uses"] == "./.github/workflows/_release.yml"
