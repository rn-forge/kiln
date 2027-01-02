"""One `kiln:doctor` replaces the per-check tasks."""

from __future__ import annotations
import pytest
import re
from pathlib import Path
from rn_forge.commons.exceptions import AppException
from rn_forge.kiln import archetypes
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.tasks import TASKS
from tests.conftest import module_findings, requires
from tests.modules.tasks.support import (
    ALL_CELLS,
    _ci_tasks,
    _codes,
    _load,
    _root,
    _root_vars,
    _run_task,
    _ci_root,
    _unmarked,
)
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config


LINT_ORDER = [
    "python:lint",
    "python:lint:imports",
    "quality:lint:markdown",
    "quality:lint:toml",
    "quality:lint:yaml",
    "kiln:doctor",
    "ci:lint:workflows",
    "python:lint:audit",
    "python:lint:licenses",
]


KILN_DOCTOR_CMDS = [
    {"cmd": "{{.KILN}} doctor .", "if": '[ -z "{{.KILN_DOCTOR_FULL}}" ]'},
    {"cmd": "{{.KILN}} doctor . --full", "if": '[ -n "{{.KILN_DOCTOR_FULL}}" ]'},
]


@pytest.mark.parametrize(("archetype", "extra"), ALL_CELLS)
def test_kiln_yml_holds_one_public_doctor_task(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    root = _ci_root(tmp_path, archetype, extra)
    cycle.apply(root)
    document = _load(root, "tasks/kiln.yml")
    assert set(document["tasks"]) == {"doctor", "diff", "apply", "pin", "upgrade"}
    assert not [n for n in ("diff", "apply") if "internal" in document["tasks"][n]]
    doctor = document["tasks"]["doctor"]
    assert "internal" not in doctor
    assert "KILN_DOCTOR_FULL=1" in doctor["desc"]
    assert doctor["cmds"] == KILN_DOCTOR_CMDS
    assert _load(root, "Taskfile.yml")["includes"]["kiln"] == "tasks/kiln.yml"


@pytest.mark.parametrize(("archetype", "extra"), ALL_CELLS)
def test_root_lint_runs_in_the_exact_order(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    root = _ci_root(tmp_path, archetype, extra)
    expected = list(LINT_ORDER)
    if archetype == ArchetypeName.PYTHON_WEB_APP:
        expected[2:2] = ["node:lint", "node:lint:format", "web:client:check"]
        expected.insert(expected.index("python:lint:audit") + 1, "node:lint:audit")
        expected.append("node:lint:licenses")
    cycle.apply(root)
    cmds = _unmarked(_load(root, "Taskfile.yml")["tasks"]["lint"]["cmds"])
    assert cmds == [{"task": name} for name in expected]


@pytest.mark.parametrize(("archetype", "extra"), ALL_CELLS)
@requires("task")
def test_doctor_runs_once(tmp_path: Path, archetype: str, extra: str) -> None:
    root = _ci_root(tmp_path, archetype, extra)
    cycle.apply(root)
    without = _run_task(root, "--dry", "lint")
    assert without.returncode == 0, without.stderr
    out = without.stdout + without.stderr
    assert out.count("kiln doctor .") == 1
    assert "--full" not in out
    asked = _run_task(root, "--dry", "lint", "KILN_DOCTOR_FULL=1")
    assert asked.returncode == 0, asked.stderr
    out = asked.stdout + asked.stderr
    assert out.count("kiln doctor . --full") == 1
    assert out.count("kiln doctor .") == 1


def test_kiln_yml_runs_the_pinned_kiln(tmp_path: Path) -> None:
    root = _root(tmp_path, extra='\n[kiln]\nref = "v9.9.9"\n')
    cycle.apply(root)
    assert _root_vars(root)["KILN"] == (
        'uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@v9.9.9" kiln'
    )


def test_kiln_itself_runs_its_working_tree(tmp_path: Path) -> None:
    root = _root(
        tmp_path, extra='\n[archetype."python-tool"]\nmodule = "rn_forge.kiln"\n'
    )
    cycle.apply(root)
    assert _root_vars(root)["KILN"] == "uv run kiln"


def test_task_order(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    pin = _load(root, "tasks/kiln.yml")["tasks"]["pin"]
    assert "internal" not in pin
    assert pin["desc"].strip()
    assert pin["cmds"] == [
        "{{.KILN}} upgrade --pin-and-apply{{if .CLI_ARGS}} {{.CLI_ARGS}}{{end}}"
    ]


def test_the_pin_task_runs_upgrade_pin_and_apply(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    sha = "0123456789abcdef0123456789abcdef01234567"
    run = _run_task(root, "--dry", "kiln:pin", "--", sha)
    assert run.returncode == 0, run.stderr
    assert f"kiln upgrade --pin-and-apply {sha}" in run.stdout + run.stderr


def test_namespace_tasks_inherit_the_pinned_kiln_from_the_root(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, extra='\n[kiln]\nref = "v9.9.9"\n')
    cycle.apply(root)
    run = _run_task(root, "--dry", "kiln:diff")
    assert run.returncode == 0, run.stderr
    assert archetypes.kiln_command("v9.9.9") + " diff" in run.stdout + run.stderr


@pytest.mark.parametrize(("archetype", "extra"), ALL_CELLS)
def test_only_the_root_names_the_kiln_commands(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    root = _ci_root(tmp_path, archetype, extra)
    cycle.apply(root)
    assert {"KILN", "DEVOPS"} <= set(_load(root, "Taskfile.yml")["vars"])
    for path in sorted((root / "tasks").glob("*.yml")):
        declared = set(_load(root, f"tasks/{path.name}").get("vars") or {})
        assert not declared & {"KILN", "DEVOPS"}, path.name


def test_the_pin_task_with_no_ref_runs_a_bare_pin_and_apply(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    run = _run_task(root, "--dry", "kiln:pin")
    assert run.returncode == 0, run.stderr
    first = next(
        line
        for line in (run.stdout + run.stderr).splitlines()
        if "--pin-and-apply" in line
    )
    assert first.rstrip().endswith(" upgrade --pin-and-apply")


def test_the_pin_task_takes_no_argument(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    pin = _load(root, "tasks/kiln.yml")["tasks"]["pin"]
    assert "preconditions" not in pin
    assert pin["cmds"][-1].endswith("{{if .CLI_ARGS}} {{.CLI_ARGS}}{{end}}")


def test_not_in_kiln(tmp_path: Path) -> None:
    root = _root(
        tmp_path, extra='\n[archetype."python-tool"]\nmodule = "rn_forge.kiln"\n'
    )
    cycle.apply(root)
    assert "pin" not in _load(root, "tasks/kiln.yml")["tasks"]


def test_the_upgrade_task_runs_the_upgrade_command(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    upgrade = _load(root, "tasks/kiln.yml")["tasks"]["upgrade"]
    assert "internal" not in upgrade
    assert upgrade["desc"].strip()
    assert "preconditions" not in upgrade
    assert upgrade["cmds"] == [
        "{{.KILN}} upgrade{{if .CLI_ARGS}} {{.CLI_ARGS}}{{end}}"
        "{{if .FORCE}} --force{{end}}"
    ]


@requires("task")
def test_the_upgrade_task_passes_the_ref_and_force(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    sha = "0123456789abcdef0123456789abcdef01234567"
    run = _run_task(root, "--dry", "kiln:upgrade", "FORCE=1", "--", sha)
    assert run.returncode == 0, run.stderr
    assert f"kiln upgrade {sha} --force" in run.stdout + run.stderr


def test_kiln_itself_has_no_upgrade_task(tmp_path: Path) -> None:
    consumer = _root(tmp_path / "consumer")
    kiln = _root(
        tmp_path / "kiln",
        extra='\n[archetype."python-tool"]\nmodule = "rn_forge.kiln"\n',
    )
    cycle.apply(consumer)
    cycle.apply(kiln)
    assert "upgrade" in _load(consumer, "tasks/kiln.yml")["tasks"]
    assert "upgrade" not in _load(kiln, "tasks/kiln.yml")["tasks"]


def test_an_unpinned_config_runs_kilns_own_ref(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    assert _root_vars(root)["KILN"] == archetypes.kiln_command(archetypes.KILN_REF)


def test_docs_generate_runs_the_pinned_kiln(tmp_path: Path) -> None:
    root = _root(tmp_path, extra='\n[kiln]\nref = "v9.9.9"\n')
    cycle.apply(root)
    docs = _load(root, "tasks/docs.yml")
    assert "vars" not in docs
    assert docs["tasks"]["generate"]["cmds"] == ["{{.KILN}} generate docs ."]


def test_docs_yml_holds_the_three_verbs(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    tasks = _load(root, "tasks/docs.yml")["tasks"]
    assert set(tasks) == {"build", "serve", "generate", "clean"}
    assert tasks["clean"]["internal"] is True
    assert not any("internal" in tasks[name] for name in ("build", "serve", "generate"))


@pytest.mark.parametrize(
    "name",
    [
        n
        for n in archetypes.shipped()
        if n not in (ArchetypeName.NODE_LIB, ArchetypeName.DOCS_SITE)
    ],
)
def test_required_validate_names_kiln_doctor(name: str) -> None:
    required = archetypes.load(name).required_validate
    assert required[required.index("python:lint") + 1] == "kiln:doctor"
    for gone in (
        "quality:lint:generated",
        "quality:lint:rn-forge-deps",
        "quality:lint:task-layout",
        "ci:lint:entrypoint",
        "ci:lint:pins",
        "ci:lint:hooks",
    ):
        assert gone not in required


TWINE = (
    'uvx --from twine==6.2.0 twine check --strict dist/"$name"/*.whl'
    ' dist/"$name"/*.tar.gz'
)


def _release_script(root: Path, task: str) -> str:
    return "\n".join(_ci_tasks(root)["tasks"][task]["cmds"])  # type: ignore[index]


def test_release_tasks_upload(tmp_path: Path) -> None:
    pypi = _root(
        tmp_path / "pypi", ArchetypeName.PYTHON_LIB, extra='\n[ci]\nrelease = "pypi"\n'
    )
    build = _release_script(pypi, "release:build")
    publish = _release_script(pypi, "release:publish")
    assert build.count("uv build") == 3
    assert build.count(TWINE) == build.count("uv build")
    for position in [m.start() for m in re.finditer("uv build", build)]:
        assert TWINE in build[position:].split("uv export")[0]
    testpypi = build[build.index('"${TESTPYPI:-}" = true') :]
    assert testpypi.index("uv build") < testpypi.index("release-state")
    assert "continue" in testpypi.split("release-state")[0]
    assert "upload=pypi" in publish
    assert 'if [ "${TESTPYPI:-}" = true ]; then upload=testpypi; fi' in publish
    assert '--notes-file "$notes" --upload "$upload" dist/"$name"/*' in publish
    plain = _root(tmp_path / "plain", ArchetypeName.PYTHON_LIB)
    for task in ("release:build", "release:publish"):
        text = _release_script(plain, task)
        for forbidden in ("twine", "TESTPYPI", "--upload", "upload="):
            assert forbidden not in text, (task, forbidden)


def test_verify_release_from_pypi(tmp_path: Path) -> None:
    pypi = _root(
        tmp_path / "pypi", ArchetypeName.PYTHON_LIB, extra='\n[ci]\nrelease = "pypi"\n'
    )
    task = _ci_tasks(pypi)["tasks"]["verify-release"]  # type: ignore[index]
    assert task["desc"] == (
        "CI only: Install the release from PyPI, outside the repository, and import it."
    )
    assert task["cmds"] == ["{{.DEVOPS}} verify-release --source pypi {{.CLI_ARGS}}"]
    plain = _ci_tasks(_root(tmp_path / "plain", ArchetypeName.PYTHON_LIB))["tasks"]
    plain_task = plain["verify-release"]  # type: ignore[index]
    assert plain_task["cmds"] == [
        "{{.DEVOPS}} verify-release --source git {{.CLI_ARGS}}"
    ]
    assert "PyPI" not in plain_task["desc"]


def test_an_extra_ref_to_an_unknown_namespace_is_refused_at_load(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, extra='\n[tasks.extra_refs]\nvalidate = ["nowhere:build"]\n')
    with pytest.raises(AppException, match=r"tasks\.extra_refs\.validate"):
        load_config(root)


def test_an_extra_ref_to_a_declared_include_loads(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        extra=(
            '\n[tasks]\nincludes = [{ namespace = "own", taskfile = "tasks/own.yml" }]\n'
            '[tasks.extra_refs]\nvalidate = ["own:go"]\n'
        ),
    )
    assert load_config(root).tasks.extra_refs == {"validate": ["own:go"]}


@requires("task")
@pytest.mark.parametrize(
    ("args", "command"),
    [((), "doctor ."), (("KILN_DOCTOR_FULL=1",), "doctor . --full")],
)
def test_the_doctor_task_runs_alone(
    tmp_path: Path, args: tuple[str, ...], command: str
) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    result = _run_task(root, "--dry", "kiln:doctor", *args)
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    lines = [line for line in output.splitlines() if line.startswith("task: [")]
    assert len(lines) == 1, output
    assert lines[0].startswith("task: [kiln:doctor] ")
    assert lines[0].endswith(f"kiln {command}")


@requires("task")
def test_the_doctor_task_fails_when_doctor_does(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    # `false` stands in for a kiln that found an error.
    result = _run_task(root, "kiln:doctor", "KILN=false")
    assert result.returncode == 201, result.stderr
