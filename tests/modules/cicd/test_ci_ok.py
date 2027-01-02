"""`checks-ok`'s `needs` come from the registry and each job's `required`."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln.modules.cicd import CICD, registry
from rn_forge.kiln.modules.cicd.config import CiJob
from tests.modules.cicd.support import _root
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

CALL = "./.github/workflows/call.yml"
ARCHETYPES = (
    ArchetypeName.PYTHON_LIB,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
    ArchetypeName.NODE_LIB,
)


def _write(
    tmp_path: Path, archetype: str = ArchetypeName.PYTHON_LIB, extra: str = ""
) -> Path:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    release = "nx-dispatch" if archetype == ArchetypeName.NODE_LIB else "tag-exists"
    text = (
        f'schema_version = 1\n\n[repository]\nname = "demo"\nowner = "rn-forge"\narchetype = "{archetype}"\n\n'
        f"[ci]\nsonar = true\n"
        f'release = "{release}"\n'
    )
    if archetype == ArchetypeName.PYTHON_LIB:
        text += '\n[archetype."python-lib"]\npackages = ["packages/alpha", "packages/beta"]\n'
    if archetype in {ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP}:
        text += f'\n[archetype."{archetype}"]\n'
        if archetype == ArchetypeName.PYTHON_WEB_APP:
            text += 'frontend = "angular"\n'
    config.write_text(text + extra, encoding="utf-8")
    return tmp_path


def _ci(root: Path) -> str:
    config = load_config(root)
    return {a.path: a.content for a in CICD.artifacts(config, root)}[
        ".github/workflows/ci.yml"
    ]


def _jobs(root: Path) -> dict[str, dict[str, object]]:
    return YamlUtils.load(_ci(root))["jobs"]


def _needs(root: Path) -> list[str]:
    return list(_jobs(root)["checks-ok"]["needs"])  # type: ignore[call-overload]


def _job(name: str, required: str = "") -> str:
    return f'\n[[ci.jobs]]\nname = "{name}"\nuses = "{CALL}"\n{required}'


def test_required_defaults_true() -> None:
    assert CiJob(name="x", uses=CALL).required is True


def test_scoped_defaults_false() -> None:
    assert CiJob(name="x", uses=CALL).scoped is False


def test_unscoped_job_renders_as_before(tmp_path: Path) -> None:
    root = _write(
        tmp_path, ArchetypeName.PYTHON_TOOL, _job("x", 'events = ["pull_request"]\n')
    )
    job = _jobs(root)["x"]
    assert job["needs"] == "validate"
    assert job["if"] == "${{ github.event_name == 'pull_request' }}"


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB]
)
def test_scoped_job_needs_plan_on_python(tmp_path: Path, archetype: str) -> None:
    root = _write(tmp_path, archetype, _job("x", "scoped = true\n"))
    job = _jobs(root)["x"]
    assert job["needs"] == ["validate", "plan"]
    assert job["if"] == "${{ needs.plan.outputs.packages != '[]' }}"


def test_scoped_job_joins_its_events_in_parentheses(tmp_path: Path) -> None:
    extra = _job("x", 'scoped = true\nevents = ["pull_request", "push"]\n')
    job = _jobs(_write(tmp_path, ArchetypeName.PYTHON_TOOL, extra))["x"]
    assert job["if"] == (
        "${{ needs.plan.outputs.packages != '[]' && "
        "(github.event_name == 'pull_request' || github.event_name == 'push') }}"
    )


def test_scoped_job_on_node_lib_reads_docs_only(tmp_path: Path) -> None:
    extra = _job("x", 'scoped = true\nevents = ["pull_request"]\n')
    job = _jobs(_write(tmp_path, ArchetypeName.NODE_LIB, extra))["x"]
    assert job["needs"] == "validate"
    assert job["if"] == (
        "${{ needs.validate.outputs.docs-only != 'true' && "
        "(github.event_name == 'pull_request') }}"
    )


def test_scoped_job_is_refused_on_docs_site(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.DOCS_SITE, sonar=False, release="none")
    config = root / ".rn-forge" / "kiln" / "config.toml"
    plain = config.read_text(encoding="utf-8")
    config.write_text(plain + _job("x"), encoding="utf-8")
    assert _ci(root)
    config.write_text(plain + _job("x", "scoped = true\n"), encoding="utf-8")
    with pytest.raises(
        ValueError, match="ci.jobs 'x' scoped = true is not available for docs-site"
    ):
        _ci(root)


def test_required_job_gates(tmp_path: Path) -> None:
    extra = _job("gate", "required = true\n") + _job("advisory", "required = false\n")
    root = _write(tmp_path, extra=extra)
    jobs = _jobs(root)
    assert "gate" in jobs["checks-ok"]["needs"]  # type: ignore[operator]
    assert "advisory" not in jobs["checks-ok"]["needs"]  # type: ignore[operator]
    assert "gate" not in jobs["ci-ok"]["needs"]  # type: ignore[operator]
    assert jobs["advisory"]["needs"] == "validate"
    assert jobs["gate"]["needs"] == "validate"


def test_registry_jobs_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _write(tmp_path, extra="\n[ci.checks]\nscorecard = true\n")
    jobs = _jobs(root)
    assert "secret-scan" in jobs["checks-ok"]["needs"]  # type: ignore[operator]
    assert "secret-scan" not in jobs["ci-ok"]["needs"]  # type: ignore[operator]
    assert all("scorecard" not in j.get("needs", []) for j in jobs.values())

    gating = replace(registry.CHECKS[-1], name="injected", job="injected-job")
    gating = replace(gating, gates=True, switch=registry.Switch.STANDARD)
    monkeypatch.setattr(registry, "CHECKS", (*registry.CHECKS, gating))
    needs = _needs(root)
    assert "injected-job" in needs
    assert "scorecard" not in needs


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_default_render_is_unchanged(tmp_path: Path, archetype: str) -> None:
    plain = _needs(_write(tmp_path / "plain", archetype))
    off = _needs(
        _write(tmp_path / "off", archetype, "\n[ci.checks]\nsecret-scan = false\n")
    )
    assert [n for n in plain if n != "secret-scan"] == off
    assert "secret-scan" not in off


# The `plan` job runs `task ci:internal-ranges`.


def _plan_steps(root: Path) -> list[str]:
    steps = _jobs(root)["plan"]["steps"]
    return [str(s.get("run", s.get("name"))) for s in steps]  # type: ignore[union-attr]


def test_plan_job_step(tmp_path: Path) -> None:
    two = _plan_steps(_write(tmp_path / "two"))
    assert "task ci:internal-ranges" in two
    assert two.index("task ci:internal-ranges") < two.index(
        'task ci:plan >> "$GITHUB_OUTPUT"'
    )

    one_root = _write(tmp_path / "one")
    config = one_root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace(
            '["packages/alpha", "packages/beta"]', '["packages/alpha"]'
        ),
        encoding="utf-8",
    )
    assert "task ci:internal-ranges" not in _plan_steps(one_root)

    for archetype in ARCHETYPES:
        if archetype == ArchetypeName.PYTHON_LIB:
            continue
        root = _write(tmp_path / archetype, archetype)
        assert "task ci:internal-ranges" not in _ci(root)


# One `ci-ok` logic, and the pre-release barrier.

STEP_IF = "contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled')"


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_same_steps(tmp_path: Path, archetype: str) -> None:
    ci = _ci(_write(tmp_path, archetype))
    assert "jq" not in ci
    jobs = YamlUtils.load(ci)["jobs"]
    for name in ("ci-ok", "checks-ok"):
        job = jobs[name]
        assert job["if"] == "always()"
        assert job["permissions"] == {}
        assert [(s["if"], s["run"]) for s in job["steps"]] == [(STEP_IF, "exit 1")]


def _barrier(archetype: str, sonar: bool) -> list[str]:
    needs = ["validate", "dependency-review"]
    if archetype == ArchetypeName.NODE_LIB:
        needs += ["test-cloud", "test-local", "smoke"]
    else:
        needs += ["plan", "test"]
        if archetype == ArchetypeName.PYTHON_WEB_APP:
            needs.append("test-frontend")
        needs += ["integration", "smoke", "suites"]
    return needs + (["sonar"] if sonar else []) + ["secret-scan"]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_barrier_needs(tmp_path: Path, archetype: str) -> None:
    extra = _job("gate", "required = true\n") + _job("advisory", "required = false\n")
    root = _write(tmp_path / "on", archetype, extra)
    assert _needs(root) == [*_barrier(archetype, True), "gate"]
    off = _write(tmp_path / "off", archetype)
    config = off / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("sonar = true", "sonar = false"),
        encoding="utf-8",
    )
    assert _needs(off) == _barrier(archetype, False)


def _after(archetype: str) -> list[str]:
    return ["release", "verify-release", "docs"]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_ci_ok_needs(tmp_path: Path, archetype: str) -> None:
    extra = _job("gate", "required = true\n")
    jobs = _jobs(_write(tmp_path, archetype, extra))
    assert jobs["ci-ok"]["needs"] == ["checks-ok", *_after(archetype)]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_release_waits_on_the_barrier(tmp_path: Path, archetype: str) -> None:
    jobs = _jobs(_write(tmp_path, archetype))
    release = jobs["release"]
    # node-lib's inactive test job is always skipped, so its release needs the barrier only.
    assert release["needs"] == (
        ["checks-ok"] if archetype == ArchetypeName.NODE_LIB else ["plan", "checks-ok"]
    )
    condition = str(release["if"])
    assert "needs.checks-ok.result == 'success'" in condition
    assert "!cancelled()" in condition
    assert "always()" not in condition
    assert "needs.sonar" not in condition
    assert "needs.validate" not in condition
    if archetype == ArchetypeName.PYTHON_LIB:
        assert "release-order != '[]'" in condition


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_skipped_passes(tmp_path: Path, archetype: str) -> None:
    jobs = _jobs(_write(tmp_path, archetype))
    for name in ("ci-ok", "checks-ok"):
        for step in jobs[name]["steps"]:  # type: ignore[attr-defined]
            assert "skipped" not in f"{step.get('if', '')}{step.get('run', '')}"


# The `secret-scan` job gates `release` and `ci-ok`.

FORK_GUARD = (
    "${{ github.event_name != 'pull_request' || "
    "github.event.pull_request.head.repo.full_name == github.repository }}"
)
OFF = "\n[ci.checks]\nsecret-scan = false\n"


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_job_shape(tmp_path: Path, archetype: str) -> None:
    job = _jobs(_write(tmp_path, archetype))["secret-scan"]
    assert job["runs-on"] == "ubuntu-latest"
    assert job["timeout-minutes"] == 10
    assert job["permissions"] == {"contents": "read"}
    steps = job["steps"]  # type: ignore[index]
    assert steps[0]["with"] == {"fetch-depth": 0, "persist-credentials": False}
    assert "actions/checkout" in steps[0]["uses"]
    assert steps[1]["uses"] == "./.github/actions/setup"
    assert [s.get("run") for s in steps[2:]] == ["task ci:secret-scan"]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_fork_guard(tmp_path: Path, archetype: str) -> None:
    assert _jobs(_write(tmp_path, archetype))["secret-scan"]["if"] == FORK_GUARD


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_secret_scan_gates_checks_ok_but_not_ci_ok(
    tmp_path: Path, archetype: str
) -> None:
    jobs = _jobs(_write(tmp_path, archetype))
    assert "secret-scan" in jobs["checks-ok"]["needs"]  # type: ignore[operator]
    assert "secret-scan" not in jobs["ci-ok"]["needs"]  # type: ignore[operator]
    steps = jobs["checks-ok"]["steps"]  # type: ignore[index]
    # A skipped scan passes, as dependency-review's does: no step tests for it.
    assert all("skipped" not in f"{s.get('if', '')}{s.get('run', '')}" for s in steps)


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_failed_scan_blocks_release(tmp_path: Path, archetype: str) -> None:
    jobs = _jobs(_write(tmp_path, archetype))
    needs = jobs["release"]["needs"]
    assert "checks-ok" in (needs if isinstance(needs, list) else [needs])
    assert "needs.checks-ok.result == 'success'" in str(jobs["release"]["if"])
    assert "secret-scan" in jobs["checks-ok"]["needs"]  # type: ignore[operator]
    assert STEP_IF in jobs["checks-ok"]["steps"][0]["if"]  # type: ignore[index]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_secret_scan_off_removes_job_and_needs(tmp_path: Path, archetype: str) -> None:
    root = _write(tmp_path, archetype, OFF)
    assert "secret-scan" not in _jobs(root)
    assert "secret-scan" not in _needs(root)


def test_declared_name() -> None:
    from rn_forge.kiln.modules.cicd.config import GENERATED_JOBS

    assert "secret-scan" in GENERATED_JOBS


# A declared job that waits for every generated check.

NOT_FAILED = (
    "!cancelled() && !contains(needs.*.result, 'failure') "
    "&& !contains(needs.*.result, 'cancelled')"
)
AFTER = "after_checks = true\n"


def _docs_site(tmp_path: Path, extra: str) -> Path:
    root = _root(tmp_path, ArchetypeName.DOCS_SITE, sonar=False, release="none")
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(config.read_text(encoding="utf-8") + extra, encoding="utf-8")
    return root


def test_after_checks_defaults_false() -> None:
    assert CiJob(name="x", uses=CALL).after_checks is False


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_after_checks_off_renders_as_before(tmp_path: Path, archetype: str) -> None:
    off = _write(tmp_path / "off", archetype, _job("x", "after_checks = false\n"))
    plain = _write(tmp_path / "plain", archetype, _job("x"))
    assert _ci(off) == _ci(plain)


def test_after_checks_off_renders_as_before_on_docs_site(tmp_path: Path) -> None:
    off = _docs_site(tmp_path / "off", _job("x", "after_checks = false\n"))
    plain = _docs_site(tmp_path / "plain", _job("x"))
    assert _ci(off) == _ci(plain)


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_after_checks_waits_for_every_generated_check(
    tmp_path: Path, archetype: str
) -> None:
    extra = _job("x", AFTER) + _job("gate")
    jobs = _jobs(_write(tmp_path, archetype, extra))
    assert jobs["x"]["needs"] == _barrier(archetype, True)
    assert {"x", "gate"} <= set(jobs["checks-ok"]["needs"])  # type: ignore[arg-type]


def test_after_checks_runs_after_a_skipped_check_and_not_after_a_failed_one(
    tmp_path: Path,
) -> None:
    jobs = _jobs(_write(tmp_path, extra=_job("x", AFTER)))
    assert jobs["x"]["if"] == f"${{{{ {NOT_FAILED} }}}}"


def test_after_checks_keeps_the_events(tmp_path: Path) -> None:
    extra = _job("x", AFTER + 'events = ["pull_request", "push"]\n')
    jobs = _jobs(_write(tmp_path, extra=extra))
    assert jobs["x"]["if"] == (
        f"${{{{ {NOT_FAILED} && "
        "(github.event_name == 'pull_request' || github.event_name == 'push') }}"
    )


@pytest.mark.parametrize(
    ("archetype", "scoped"),
    [
        (ArchetypeName.PYTHON_TOOL, "needs.plan.outputs.packages != '[]'"),
        (ArchetypeName.NODE_LIB, "needs.validate.outputs.docs-only != 'true'"),
    ],
)
def test_after_checks_keeps_scoped(tmp_path: Path, archetype: str, scoped: str) -> None:
    extra = _job("x", AFTER + 'scoped = true\nevents = ["push"]\n')
    job = _jobs(_write(tmp_path, archetype, extra))["x"]
    assert job["needs"] == _barrier(archetype, True)
    assert job["if"] == (
        f"${{{{ {NOT_FAILED} && {scoped} && (github.event_name == 'push') }}}}"
    )


def test_after_checks_omits_a_check_that_is_off(tmp_path: Path) -> None:
    jobs = _jobs(_write(tmp_path, extra=OFF + _job("x", AFTER)))
    assert "secret-scan" not in jobs["x"]["needs"]  # type: ignore[operator]


def test_after_checks_on_docs_site(tmp_path: Path) -> None:
    jobs = _jobs(_docs_site(tmp_path, _job("x", AFTER)))
    needs = jobs["x"]["needs"]
    assert needs == [n for n in jobs["checks-ok"]["needs"] if n != "x"]  # type: ignore[attr-defined]
    assert "secret-scan" in needs  # type: ignore[operator]


def test_an_optional_job_can_wait_for_the_checks(tmp_path: Path) -> None:
    extra = _job("x", "required = false\n" + AFTER)
    jobs = _jobs(_write(tmp_path, extra=extra))
    assert jobs["x"]["needs"] == _barrier(ArchetypeName.PYTHON_LIB, True)
    assert "x" not in jobs["checks-ok"]["needs"]  # type: ignore[operator]
