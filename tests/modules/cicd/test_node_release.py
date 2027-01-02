"""The node package job and dispatch release."""

from __future__ import annotations
import pytest
from rn_forge.commons.exceptions import AppException
from pathlib import Path
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln import checks
from rn_forge.kiln.modules.core.pins import load_pins
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.tasks import TASKS
from tests.conftest import LIB_PACKAGES, write_config
from tests.modules.cicd.support import (
    ARCHETYPES,
    CI_YML,
    _ci_jobs,
    _node_lib_ci,
    _rendered,
    _root,
)
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config


def test_package_job_matches_ngkit(tmp_path: Path) -> None:
    job = _node_lib_ci(tmp_path)["jobs"]["smoke"]  # type: ignore[index]
    pins = load_pins()
    assert job["needs"] == ["validate", "test-cloud", "test-local"]
    assert job["if"] == (
        "${{ always() && (needs.test-cloud.result == 'success' "
        "|| needs.test-local.result == 'success') }}"
    )
    assert job["timeout-minutes"] == 15
    assert job["permissions"] == {"contents": "read"}
    checkout, setup, pack, upload = job["steps"]
    assert checkout["with"] == {
        "filter": "tree:0",
        "fetch-depth": 0,
        "persist-credentials": False,
    }
    assert setup["uses"].startswith("./.github/actions/setup")
    assert pack["run"] == "task ci:smoke"
    upload_pin = pins["upload-artifact"]
    assert upload["uses"] == f"{upload_pin['uses']}@{upload_pin['sha']}"
    assert upload["with"] == {
        "name": "package-tarballs",
        "path": "dist/tarballs/*.tgz",
        "retention-days": 14,
    }


def test_ci_ok_needs_smoke_even_without_sonar(tmp_path: Path) -> None:
    on = _ci_jobs(_root(tmp_path / "on", ArchetypeName.NODE_LIB))
    assert on["checks-ok"]["needs"][-2:] == ["sonar", "secret-scan"]  # type: ignore[index]
    off = _ci_jobs(_root(tmp_path / "off", ArchetypeName.NODE_LIB, sonar=False))
    assert off["checks-ok"]["needs"][-2:] == ["smoke", "secret-scan"]  # type: ignore[index]
    assert off["ci-ok"]["needs"] == ["checks-ok", "release", "verify-release", "docs"]  # type: ignore[index]
    assert "smoke" in off


RELEASE_YML = ".github/workflows/release.yml"


def test_nx_dispatch_is_node_libs_default(tmp_path: Path) -> None:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(
        'schema_version = 1\n\n[repository]\nname = "demo"\nowner = "rn-forge"\narchetype = "node-lib"\n',
        encoding="utf-8",
    )
    rendered = _rendered(tmp_path)
    assert RELEASE_YML not in rendered
    assert "release" in YamlUtils.load(rendered[CI_YML])["jobs"]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_nx_dispatch_is_refused_elsewhere(tmp_path: Path, archetype: str) -> None:
    root = _root(tmp_path, archetype, release="nx-dispatch")
    with pytest.raises(AppException, match=r"ci\.release"):
        load_config(root)


@pytest.mark.parametrize("release", ["tag-exists", "pypi"])
def test_node_lib_refuses_the_other_modes(tmp_path: Path, release: str) -> None:
    root = _root(tmp_path, ArchetypeName.NODE_LIB, release=release)
    with pytest.raises(AppException, match=r"ci\.release"):
        load_config(root)


def test_release_none_renders_no_release_yml_and_no_release_tasks(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, ArchetypeName.NODE_LIB, release="none")
    rendered = _rendered(root)
    assert RELEASE_YML not in rendered
    jobs = YamlUtils.load(rendered[CI_YML])["jobs"]
    assert "release" not in jobs
    assert "release" not in jobs["ci-ok"]["needs"]
    config = load_config(root)
    tasks = {a.path: a.content for a in TASKS.artifacts(config, root)}["tasks/ci.yml"]
    assert "release:" not in tasks
    assert "published-install" not in tasks


def test_the_rendered_run_lines_name_no_forbidden_tool(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, ArchetypeName.NODE_LIB)
    cycle.apply(root)
    codes = [f.code for f in checks.run(root)]
    assert not [c for c in codes if c.startswith("ci.entrypoint")], codes


def _independent_files(tmp_path: Path) -> dict[str, str]:
    root = write_config(
        tmp_path,
        ArchetypeName.NODE_LIB,
        name="demo",
        release="npm",
        tail='\n[archetype.node-lib]\nrelease_group = "independent"\n',
    )
    return _rendered(root)


def test_independent_release_job_keys_on_tags(tmp_path: Path) -> None:
    files = _independent_files(tmp_path)
    release = YamlUtils.load(files[".github/workflows/_release.yml"])
    steps = {s.get("name"): s for s in release["jobs"]["release"]["steps"]}
    assert 'Update rolling "latest" release' not in steps
    tags = "${{ steps.state.outputs.tags != '' }}"
    new = "${{ steps.state.outputs.new != '' }}"
    for name in (
        "Publish",
        "Create the draft GitHub Release",
        "Publish the GitHub Release",
    ):
        assert steps[name]["if"] == tags, name
    for name in ("Tag the release", "Push the tag"):
        assert steps[name]["if"] == new, name
    assert "tags" in release["on"]["workflow_call"]["outputs"]


def test_independent_verify_release_takes_the_tags(tmp_path: Path) -> None:
    files = _independent_files(tmp_path)
    job = YamlUtils.load(files[CI_YML])["jobs"]["verify-release"]
    assert job["with"]["tags"] == "${{ needs.release.outputs.tags }}"
    verify = YamlUtils.load(files[".github/workflows/_verify-release.yml"])
    assert verify["on"]["workflow_call"]["inputs"]["tags"]["required"] is True


def _node_release(tmp_path: Path, release: str, group: str) -> dict[str, str]:
    root = write_config(
        tmp_path,
        ArchetypeName.NODE_LIB,
        name="demo",
        release=release,
        tail=f'\n[archetype.node-lib]\nrelease_group = "{group}"\n',
    )
    return _rendered(root)


def _release_job(files: dict[str, str]) -> dict:
    return YamlUtils.load(files[".github/workflows/_release.yml"])["jobs"]["release"]


@pytest.mark.parametrize("group", ["fixed", "independent"])
def test_nx_dispatch_release_never_calls_npm(tmp_path: Path, group: str) -> None:
    files = _node_release(tmp_path, "nx-dispatch", group)
    job = _release_job(files)
    assert "Publish" not in [s.get("name") for s in job["steps"]]
    assert "task ci:release:publish" not in files[".github/workflows/_release.yml"]
    assert "environment" not in job
    assert "registry-url" not in files[".github/workflows/_release.yml"]


@pytest.mark.parametrize("group", ["fixed", "independent"])
def test_npm_release_publishes_by_trusted_publishing(
    tmp_path: Path, group: str
) -> None:
    files = _node_release(tmp_path, "npm", group)
    text = files[".github/workflows/_release.yml"]
    job = _release_job(files)
    assert job["environment"] == "npm"
    assert list(job).index("environment") == list(job).index("timeout-minutes") + 1
    assert job["permissions"]["id-token"] == "write"
    publish = [s for s in job["steps"] if s.get("name") == "Publish"]
    assert [s["run"] for s in publish] == ["task ci:release:publish"]
    assert "NODE_AUTH_TOKEN" not in text
    assert "NODE_AUTH_TOKEN" not in files[CI_YML]
    ci_release = YamlUtils.load(files[CI_YML])["jobs"]["release"]
    assert ci_release["permissions"]["id-token"] == "write"


@pytest.mark.parametrize("group", ["fixed", "independent"])
def test_npm_release_needs_node_lib(tmp_path: Path, group: str) -> None:
    root = write_config(
        tmp_path,
        ArchetypeName.PYTHON_LIB,
        name="demo",
        release="npm",
        packages=LIB_PACKAGES,
    )
    with pytest.raises(
        AppException, match=r"ci\.release = 'npm' is not available for python-lib"
    ):
        load_config(root)


@pytest.mark.parametrize("release", ["nx-dispatch", "npm"])
@pytest.mark.parametrize("group", ["fixed", "independent"])
def test_node_release_attests_before_pushing(
    tmp_path: Path, release: str, group: str
) -> None:
    files = _node_release(tmp_path, release, group)
    job = _release_job(files)
    names = [s.get("name") for s in job["steps"]]
    order = [
        "Rebuild and verify",
        "Generate SBOMs",
        "Attest the tarballs and SBOMs",
        "Push the tag",
    ]
    assert [names.index(n) for n in order] == sorted(names.index(n) for n in order)
    attest = job["steps"][names.index("Attest the tarballs and SBOMs")]
    subjects = attest["with"]["subject-path"]
    assert "dist/tarballs/*.tgz" in subjects
    assert "dist/tarballs/*.cdx.json" in subjects
    ci_release = YamlUtils.load(files[CI_YML])["jobs"]["release"]
    for permissions in (job["permissions"], ci_release["permissions"]):
        assert permissions["attestations"] == "write"
        assert permissions["id-token"] == "write"
