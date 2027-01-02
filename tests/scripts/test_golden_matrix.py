"""Render and validate every cell.

The one render test runs `kiln new` for real (`uv init` included), and carries no marker of its own.
"""

from __future__ import annotations

import difflib
import importlib.util
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
from tests.conftest import git
from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "golden_matrix.py"

NAMES = [
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_LIB,
    "python-web-api-backend=fastapi",
    "python-web-app-backend=fastapi-frontend=angular",
    ArchetypeName.NODE_LIB,
    ArchetypeName.DOCS_SITE,
]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("golden_matrix", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["golden_matrix"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def matrix() -> ModuleType:
    return _load()


def test_cells_are_shipped_archetypes(matrix: ModuleType) -> None:
    assert [cell.name for cell in matrix.CELLS] == NAMES
    shipped = archetypes.shipped()
    assert all(cell.archetype in shipped for cell in matrix.CELLS)


def test_no_rendered_file_depends_on_the_seed_table(
    matrix: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def rendered() -> dict[str, dict[str, bytes]]:
        return {cell.name: matrix.snapshot_files(cell) for cell in matrix.CELLS}

    before = rendered()
    for name in archetypes.RN_FORGE_SEEDS:
        monkeypatch.setitem(archetypes.RN_FORGE_SEEDS, name, "99.0.0")
    assert rendered() == before


def test_goldens_directory_is_gitignored() -> None:
    done = subprocess.run(["git", "check-ignore", "-q", ".goldens"], cwd=ROOT)
    assert done.returncode == 0


@pytest.mark.network
def test_render_one_cell(matrix: ModuleType, tmp_path: Path) -> None:
    cell = next(c for c in matrix.CELLS if c.name == ArchetypeName.PYTHON_APP)
    dest = tmp_path / cell.name
    matrix.render_cell(cell, dest, ["uv", "run", "--project", str(ROOT), "kiln"])
    for relative in (CONFIG_PATH.as_posix(), "Taskfile.yml", "pyproject.toml"):
        assert (dest / relative).is_file(), relative


def test_remove_retries_a_directory_not_empty(
    matrix: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cell = tmp_path / "cell"
    (cell / ".uv-cache").mkdir(parents=True)
    real = matrix.shutil.rmtree
    calls: list[Path] = []

    def flaky(path: Path) -> None:
        calls.append(path)
        if len(calls) == 1:
            raise OSError(66, "Directory not empty")
        real(path)

    monkeypatch.setattr(matrix.shutil, "rmtree", flaky)
    monkeypatch.setattr(matrix.time, "sleep", lambda _: None)
    matrix._remove(cell)
    assert not cell.exists()
    assert len(calls) == 2

    def stuck(path: Path) -> None:
        calls.append(path)
        raise OSError(66, "Directory not empty")

    calls.clear()
    monkeypatch.setattr(matrix.shutil, "rmtree", stuck)
    with pytest.raises(OSError, match="Directory not empty"):
        matrix._remove(cell)
    assert len(calls) == 3


def test_ref_dir_maps_a_ref_to_a_directory_name(
    matrix: ModuleType, tmp_path: Path
) -> None:
    assert matrix.ref_dir("") == "working"
    assert matrix.ref_dir("feature/v1") == "feature-v1"
    assert matrix.ref_dir("main") != matrix.ref_dir("feature/v1")
    assert tmp_path / matrix.ref_dir("main") != tmp_path / matrix.ref_dir("v1")


def test_validate_reports_every_cell(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for name in NAMES:
        (tmp_path / "working" / name).mkdir(parents=True)
    failing = tmp_path / "working" / NAMES[1]
    calls: list[Path] = []

    def fake_run(cmd: list[str], cwd: Path) -> bool:
        calls.append(cwd)
        return cwd != failing

    monkeypatch.setattr(matrix, "run", fake_run)
    assert matrix.validate("", tmp_path) == 1
    out = capsys.readouterr().out
    for name in NAMES:
        assert name in out
    rows = [
        line
        for line in out.splitlines()
        if "|" in line and "FAIL" in line.split("|")[-1]
    ]
    assert len(rows) == 1 and NAMES[1] in rows[0]
    assert tmp_path / "working" / NAMES[-1] in calls


def test_validate_runs_setup_then_validate(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for name in NAMES:
        (tmp_path / "working" / name).mkdir(parents=True)
    calls: list[tuple[list[str], Path]] = []

    def fake_run(cmd: list[str], cwd: Path) -> bool:
        calls.append((cmd, cwd))
        return True

    monkeypatch.setattr(matrix, "run", fake_run)
    assert matrix.validate("", tmp_path) == 0
    task = ["task", "-t", "Taskfile.yml"]
    overrides = _overrides()
    for name in NAMES:
        cell = tmp_path / "working" / name
        cmds = [cmd for cmd, cwd in calls if cwd == cell]
        assert cmds[0] == [*task, "setup", *overrides]
        assert cmds[1] == [*task, "validate", *overrides]
    assert ["uv", "sync"] not in [cmd for cmd, _ in calls]
    assert "setup+validate" in capsys.readouterr().out


def _overrides() -> list[str]:
    """The `task` arguments that make a cell run this interpreter's `kiln` and `kiln-devops`."""
    bin_dir = Path(sys.executable).parent
    pairs = (("KILN", "kiln"), ("DEVOPS", "kiln-devops"))
    return [f"{var}={shlex.quote(str(bin_dir / name))}" for var, name in pairs]


def _fake_run(
    matrix: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> list[tuple[list[str], Path]]:
    """Make every command of *matrix* succeed, and return the calls as they arrive."""
    calls: list[tuple[list[str], Path]] = []
    monkeypatch.setattr(matrix, "run", lambda cmd, cwd: not calls.append((cmd, cwd)))
    return calls


def test_validate_checks_the_working_cells_with_this_kiln(
    matrix: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for ref in ("working", "v1"):
        for name in NAMES:
            (tmp_path / ref / name).mkdir(parents=True)
    calls = _fake_run(matrix, monkeypatch)
    assert matrix.validate("", tmp_path) == 0
    tasks = [cmd for cmd, _ in calls if cmd[0] == "task"]
    assert len(tasks) == 3 * len(NAMES)
    assert all(cmd[-2:] == _overrides() for cmd in tasks)

    calls.clear()
    assert matrix.validate("v1", tmp_path) == 0
    assert calls
    assert not [arg for cmd, _ in calls for arg in cmd if arg.startswith("KILN=")]


@pytest.mark.parametrize("ref", ["", "v1"])
def test_one_archetype_renders_and_validates_alone(
    matrix: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ref: str
) -> None:
    monkeypatch.setattr(matrix, "GOLDENS", tmp_path)
    cell = tmp_path / (ref or "working") / ArchetypeName.DOCS_SITE
    cell.mkdir(parents=True)
    checked = _fake_run(matrix, monkeypatch)
    rendered: list[str] = []
    monkeypatch.setattr(
        matrix, "render_cell", lambda cell, dest, kiln: rendered.append(dest.name)
    )
    argv = [*([ref] if ref else []), "--archetype", ArchetypeName.DOCS_SITE]
    assert matrix.main(["validate", *argv]) == 0
    assert {cwd for _, cwd in checked} == {cell}
    assert matrix.main(["render", *argv]) == 0
    assert rendered == [ArchetypeName.DOCS_SITE]


@pytest.mark.parametrize("command", ["render", "validate"])
def test_an_unknown_archetype_is_an_error(
    matrix: ModuleType, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    assert matrix.main([command, "--archetype", "nope"]) == 2
    assert ArchetypeName.DOCS_SITE in capsys.readouterr().err


def test_ci_validates_four_archetypes() -> None:
    workflow = YamlUtils.load(
        (ROOT / ".github/workflows/golden-render.yml").read_text(encoding="utf-8")
    )
    job = workflow["jobs"]["golden-validate"]
    names = job["strategy"]["matrix"]["archetype"]
    expected = [
        ArchetypeName.PYTHON_LIB,
        ArchetypeName.PYTHON_WEB_APP,
        ArchetypeName.NODE_LIB,
        ArchetypeName.DOCS_SITE,
    ]
    assert sorted(names) == sorted(expected)
    assert set(names) <= set(archetypes.shipped())
    runs = [step.get("run", "") for step in job["steps"]]
    for command in ("render", "validate"):
        assert f'task self:golden:{command} ARCHETYPE="$ARCHETYPE"' in runs


def test_missing_cell_is_a_fail_row(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(matrix, "run", lambda cmd, cwd: True)
    assert matrix.validate("", tmp_path) == 1
    assert capsys.readouterr().out.count("FAIL") >= len(NAMES)


def test_golden_tasks_are_described_and_public() -> None:
    tasks = YamlUtils.load((ROOT / "tasks" / "self.yml").read_text(encoding="utf-8"))
    for name in ("golden:render", "golden:validate"):
        assert str(tasks["tasks"][name]["desc"]).strip()
        assert not tasks["tasks"][name].get("internal")
    root = YamlUtils.load((ROOT / "Taskfile.yml").read_text(encoding="utf-8"))
    assert root["includes"]["self"] == "tasks/self.yml"


def _write(root: Path, files: dict[str, str]) -> None:
    for relative, text in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def test_normalize_maps_the_cell_name_to_the_archetype(matrix: ModuleType) -> None:
    assert (
        matrix.normalize("golden-app", "golden-app", ArchetypeName.PYTHON_APP)
        == ArchetypeName.PYTHON_APP
    )
    assert (
        matrix.normalize("golden_app", "golden-app", ArchetypeName.PYTHON_APP)
        == "python_app"
    )
    # The cell side maps its own name to itself, so an archetype equal to it stays.
    text = 'archetype = "python-app"\n'
    assert (
        matrix.normalize(text, ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_APP)
        == text
    )


PARITY = (
    "nx.json",
    "package.json",
    "pnpm-workspace.yaml",
    "eslint.config.mjs",
    "tsconfig.base.json",
    ".nvmrc",
    ".gitignore",
    ".vscode/extensions.json",
    "tasks/node.yml",
)


def _parity_files(**changes: str | None) -> dict[str, str]:
    """Nine parity files with nested JSON and YAML; *changes* replaces or (None) drops by name."""
    files = {
        "nx.json": json.dumps({"a": {"b": [1, {"c": 2}]}}),
        "package.json": json.dumps(
            {"dependencies": {"rxjs": "1"}, "devDependencies": {"nx": "1"}}
        ),
        "pnpm-workspace.yaml": "packages:\n  - libs/*\nsettings:\n  deep:\n    key: 1\n",
        "eslint.config.mjs": "export default [];\n",
        "tsconfig.base.json": json.dumps({"compilerOptions": {"paths": {"x": ["y"]}}}),
        ".nvmrc": "24\n",
        ".gitignore": ".nx\n",
        ".vscode/extensions.json": json.dumps({"recommendations": ["a"]}),
        "tasks/node.yml": "version: '3'\ntasks:\n  a:\n    cmds: [b]\n",
    }
    files.update({k: v for k, v in changes.items() if v is not None})
    return {k: v for k, v in files.items() if changes.get(k, "") is not None}


def _package(deps: dict[str, str], dev: dict[str, str] | None = None) -> str:
    return json.dumps(
        {"dependencies": deps, "devDependencies": dev or {"nx": "1"}}, indent=4
    )


def _cells(
    tmp_path: Path, lib: dict[str, str], web: dict[str, str]
) -> tuple[Path, Path]:
    _write(tmp_path / "lib", lib)
    _write(tmp_path / "web", web)
    return tmp_path / "lib", tmp_path / "web"


def test_parity_files_are_the_nine(matrix: ModuleType) -> None:
    assert matrix.PARITY_FILES == PARITY


def test_identical_parity_cells_report_nothing(
    matrix: ModuleType, tmp_path: Path
) -> None:
    lib, web = _cells(tmp_path, _parity_files(), _parity_files())
    assert matrix.parity_cells(lib, web) == []


def test_json_and_yaml_may_differ_in_layout_only(
    matrix: ModuleType, tmp_path: Path
) -> None:
    web_files = _parity_files(
        **{
            "nx.json": json.dumps({"a": {"b": [1, {"c": 2}]}}, indent=8),
            "pnpm-workspace.yaml": (
                "settings: {deep: {key: 1}}\npackages: ['libs/*']\n"
            ),
            "tsconfig.base.json": json.dumps(
                {"compilerOptions": {"paths": {"x": ["y"]}}}, indent=1
            ),
        }
    )
    lib, web = _cells(tmp_path, _parity_files(), web_files)
    assert matrix.parity_cells(lib, web) == []


@pytest.mark.parametrize("name", ["eslint.config.mjs", ".nvmrc", ".gitignore"])
def test_other_files_compare_as_bytes(
    matrix: ModuleType, tmp_path: Path, name: str
) -> None:
    lib, web = _cells(tmp_path, _parity_files(), _parity_files(**{name: "x\n"}))
    assert [line for line in matrix.parity_cells(lib, web) if name in line]


def test_tasks_node_yml_compares_parsed(matrix: ModuleType, tmp_path: Path) -> None:
    layout = "version: '3'\ntasks:\n  a:\n    cmds:\n      - b\n"
    lib, web = _cells(
        tmp_path, _parity_files(), _parity_files(**{"tasks/node.yml": layout})
    )
    assert matrix.parity_cells(lib, web) == []
    changed = "version: '3'\ntasks:\n  a:\n    cmds:\n      - c\n"
    lib, web = _cells(
        tmp_path / "b", _parity_files(), _parity_files(**{"tasks/node.yml": changed})
    )
    lines = matrix.parity_cells(lib, web)
    assert len(lines) == 1 and "tasks/node.yml" in lines[0]


def _node_yml(*extra: str) -> str:
    return "version: '3'\ntasks:\n  a:\n    cmds: [b]\n" + "".join(
        f"  {name}:\n    cmds: [x]\n" for name in extra
    )


def test_parity_allows_the_lib_version_task(matrix: ModuleType, tmp_path: Path) -> None:
    assert matrix.LIB_ONLY_TASKS == ("version",)
    lib, web = _cells(
        tmp_path,
        _parity_files(**{"tasks/node.yml": _node_yml("version")}),
        _parity_files(),
    )
    assert matrix.parity_cells(lib, web) == []
    lib, web = _cells(
        tmp_path / "web",
        _parity_files(),
        _parity_files(**{"tasks/node.yml": _node_yml("version")}),
    )
    assert [line for line in matrix.parity_cells(lib, web) if "tasks/node.yml" in line]
    lib, web = _cells(
        tmp_path / "other",
        _parity_files(**{"tasks/node.yml": _node_yml("publish")}),
        _parity_files(),
    )
    assert [line for line in matrix.parity_cells(lib, web) if "tasks/node.yml" in line]


GITIGNORE_GROUPS = (
    "# Python tool caches\n.pytest_cache/\n.ruff_cache/\n\n"
    "# Coverage output\n.coverage\nhtmlcov/\n\n"
)


def test_parity_allows_the_web_python_groups(
    matrix: ModuleType, tmp_path: Path
) -> None:
    assert matrix.WEB_ONLY_GITIGNORE_GROUPS == (
        "# Python tool caches",
        "# Coverage output",
    )
    base = "# Nx\n.nx\n\n"
    web_text = "# Nx\n.nx\n\n" + GITIGNORE_GROUPS + "# End\ndist\n"
    lib_text = base + "# End\ndist\n"
    lib, web = _cells(
        tmp_path,
        _parity_files(**{".gitignore": lib_text}),
        _parity_files(**{".gitignore": web_text}),
    )
    assert matrix.parity_cells(lib, web) == []
    lib, web = _cells(
        tmp_path / "swap",
        _parity_files(**{".gitignore": web_text}),
        _parity_files(**{".gitignore": lib_text}),
    )
    assert [line for line in matrix.parity_cells(lib, web) if ".gitignore" in line]
    lib, web = _cells(
        tmp_path / "extra",
        _parity_files(**{".gitignore": lib_text}),
        _parity_files(**{".gitignore": web_text + "extra\n"}),
    )
    assert [line for line in matrix.parity_cells(lib, web) if ".gitignore" in line]


@pytest.mark.parametrize(
    ("name", "changed"),
    [
        ("nx.json", json.dumps({"a": {"b": [1, {"c": 3}]}})),
        (
            "tsconfig.base.json",
            json.dumps({"compilerOptions": {"paths": {"x": ["z"]}}}),
        ),
        (".vscode/extensions.json", json.dumps({"recommendations": ["b"]})),
        (
            "pnpm-workspace.yaml",
            "packages:\n  - libs/*\nsettings:\n  deep:\n    key: 2\n",
        ),
        (".nvmrc", "22\n"),
        (".gitignore", ".nx\n.venv\n"),
    ],
)
def test_a_value_difference_names_the_path(
    matrix: ModuleType, tmp_path: Path, name: str, changed: str
) -> None:
    lib, web = _cells(tmp_path, _parity_files(), _parity_files(**{name: changed}))
    lines = matrix.parity_cells(lib, web)
    assert len(lines) == 1 and name in lines[0]


@pytest.mark.parametrize("name", PARITY)
def test_a_file_missing_from_the_web_side_is_reported(
    matrix: ModuleType, tmp_path: Path, name: str
) -> None:
    lib, web = _cells(tmp_path, _parity_files(), _parity_files(**{name: None}))
    lines = matrix.parity_cells(lib, web)
    assert len(lines) == 1 and name in lines[0] and "web" in lines[0]


@pytest.mark.parametrize("name", PARITY)
def test_a_file_missing_from_the_lib_side_is_reported(
    matrix: ModuleType, tmp_path: Path, name: str
) -> None:
    lib, web = _cells(tmp_path, _parity_files(**{name: None}), _parity_files())
    lines = matrix.parity_cells(lib, web)
    assert len(lines) == 1 and name in lines[0] and "lib" in lines[0]


def test_a_file_missing_from_both_sides_is_reported(
    matrix: ModuleType, tmp_path: Path
) -> None:
    lib, web = _cells(
        tmp_path, _parity_files(**{".nvmrc": None}), _parity_files(**{".nvmrc": None})
    )
    assert [line for line in matrix.parity_cells(lib, web) if ".nvmrc" in line]


def test_the_web_side_may_add_rn_forge_ng_to_dependencies(
    matrix: ModuleType, tmp_path: Path
) -> None:
    lib = _parity_files(**{"package.json": _package({"rxjs": "1"})})
    web = _parity_files(
        **{"package.json": _package({"rxjs": "1", "@rn-forge/ng": "file:x.tgz"})}
    )
    lib_dir, web_dir = _cells(tmp_path, lib, web)
    assert matrix.parity_cells(lib_dir, web_dir) == []


@pytest.mark.parametrize("section", ["dependencies", "devDependencies"])
def test_any_other_web_dependency_is_a_difference(
    matrix: ModuleType, tmp_path: Path, section: str
) -> None:
    deps, dev = {"rxjs": "1", "@rn-forge/ng": "x"}, {"nx": "1"}
    (deps if section == "dependencies" else dev)["left-pad"] = "1"
    lib = _parity_files(**{"package.json": _package({"rxjs": "1"})})
    web = _parity_files(**{"package.json": _package(deps, dev)})
    lib_dir, web_dir = _cells(tmp_path, lib, web)
    lines = matrix.parity_cells(lib_dir, web_dir)
    assert len(lines) == 1 and "package.json" in lines[0]


def test_rn_forge_ng_in_web_dev_dependencies_is_a_difference(
    matrix: ModuleType, tmp_path: Path
) -> None:
    lib = _parity_files(**{"package.json": _package({"rxjs": "1"})})
    web = _parity_files(
        **{"package.json": _package({"rxjs": "1"}, {"nx": "1", "@rn-forge/ng": "x"})}
    )
    lib_dir, web_dir = _cells(tmp_path, lib, web)
    assert matrix.parity_cells(lib_dir, web_dir) != []


def test_rn_forge_ng_on_the_lib_side_is_a_difference(
    matrix: ModuleType, tmp_path: Path
) -> None:
    ng = _package({"rxjs": "1", "@rn-forge/ng": "x"})
    lib_dir, web_dir = _cells(
        tmp_path,
        _parity_files(**{"package.json": ng}),
        _parity_files(**{"package.json": ng}),
    )
    assert matrix.parity_cells(lib_dir, web_dir) != []
    # Lib-only, with the web side lacking it too, differs as well.
    lib_only = _parity_files(**{"package.json": ng})
    web_none = _parity_files(**{"package.json": _package({"rxjs": "1"})})
    lib_dir, web_dir = _cells(tmp_path / "b", lib_only, web_none)
    assert matrix.parity_cells(lib_dir, web_dir) != []


def test_other_package_json_keys_still_compare(
    matrix: ModuleType, tmp_path: Path
) -> None:
    lib = _parity_files(**{"package.json": _package({"rxjs": "1"})})
    web = json.loads(_package({"rxjs": "1", "@rn-forge/ng": "x"}))
    web["packageManager"] = "pnpm@1"
    lib_dir, web_dir = _cells(
        tmp_path, lib, _parity_files(**{"package.json": json.dumps(web)})
    )
    assert len(matrix.parity_cells(lib_dir, web_dir)) == 1


def _matrix_goldens(
    matrix: ModuleType,
    root: Path,
    web_files: dict[str, str],
    python: dict[str, str] | None = None,
) -> None:
    python = _py_cell() if python is None else python
    for cell in matrix.CELLS:
        if cell.archetype == ArchetypeName.NODE_LIB:
            _write(root / "working" / cell.name, _parity_files())
        elif cell.archetype == ArchetypeName.PYTHON_WEB_APP:
            _write(root / "working" / cell.name, {**python, **web_files})
        else:
            _write(root / "working" / cell.name, python)


def test_main_parity_passes_when_the_cells_match(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _matrix_goldens(matrix, tmp_path, _parity_files())
    monkeypatch.setattr(matrix, "GOLDENS", tmp_path)
    assert matrix.main(["parity"]) == 0
    assert capsys.readouterr().err == ""


def test_main_parity_prints_each_line_and_exits_1(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _matrix_goldens(matrix, tmp_path, _parity_files(**{".nvmrc": "22\n"}))
    monkeypatch.setattr(matrix, "GOLDENS", tmp_path)
    assert matrix.main(["parity"]) == 1
    assert ".nvmrc" in capsys.readouterr().out


def test_main_parity_errors_when_a_cell_is_not_rendered(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(matrix, "GOLDENS", tmp_path)
    assert matrix.main(["parity"]) == 1
    assert "golden:render" in capsys.readouterr().err
    # One cell present, the other absent: still an error, never success.
    lib_name = next(
        c.name for c in matrix.CELLS if c.archetype == ArchetypeName.NODE_LIB
    )
    _write(tmp_path / "working" / lib_name, _parity_files())
    assert matrix.main(["parity"]) == 1


def test_main_parity_takes_no_argument(matrix: ModuleType) -> None:
    assert matrix.main(["parity", "extra"]) == 2


def test_task_golden_parity_calls_the_command() -> None:
    tasks = YamlUtils.load((ROOT / "tasks" / "self.yml").read_text(encoding="utf-8"))
    task = tasks["tasks"]["golden:parity"]
    assert str(task["desc"]).strip()
    assert task["cmds"] == ["uv run python scripts/golden_matrix.py parity"]


@pytest.mark.docs
def test_the_policy_names_the_parity_check() -> None:
    page = (
        ROOT
        / "docs/specs/epics/E31-E40/E32-render-matrix-and-tests/F32.2-the-render-matrix.md"
    ).read_text(encoding="utf-8")
    policy = page.split("## Template review policy")[1].split("\n## ")[0]
    assert "self:golden:parity" in policy


PY_CELLS = NAMES[:5]
PY_TASKS = (
    "install lint lint:imports lint:audit lint:licenses format typecheck test"
    " test:coverage build version"
).split()
PY_DEV = '"actionlint-py>=1.7", "pyright>=1.1", "pytest>=9.1", "ruff>=0.16"'


def _py_cell(
    *,
    tasks: list[str] | None = None,
    glob: str = "tests/*",
    pyright: str = "",
    pytest_extra: str = "",
    dev: str = PY_DEV,
) -> dict[str, str]:
    names = PY_TASKS if tasks is None else tasks
    task_yml = "version: '3'\ntasks:\n" + "".join(
        f"  {n}:\n    cmds: [echo]\n" for n in names
    )
    pyproject = (
        '[project]\nname = "x"\n\n'
        "[tool.pyright]\n"
        f'typeCheckingMode = "strict"\n{pyright}\n'
        "[tool.pytest.ini_options]\n"
        f'addopts = "-ra"\n{pytest_extra}\n'
        f'[tool.ruff.lint.per-file-ignores]\n"{glob}" = ["ANN", "S101"]\n\n'
        f"[dependency-groups]\ndev = [{dev}]\n"
    )
    return {"tasks/python.yml": task_yml, "pyproject.toml": pyproject}


def _py_cells(tmp_path: Path, **per_cell: dict[str, str]) -> dict[str, Path]:
    cells: dict[str, Path] = {}
    for name in PY_CELLS:
        _write(tmp_path / name, per_cell.get(name, _py_cell()))
        cells[name] = tmp_path / name
    return cells


LIB_EXTRAS = {
    "pyright": 'include = ["packages"]\n',
    "pytest_extra": 'testpaths = ["packages"]\n',
    "glob": "**/tests/*",
    "dev": '{ include-group = "workspace" }, "coverage[toml]>=7.9", ' + PY_DEV,
}


def test_identical_python_parity_cells_report_nothing(
    matrix: ModuleType, tmp_path: Path
) -> None:
    assert matrix.python_parity_cells(_py_cells(tmp_path)) == []


def test_a_pyright_value_difference_names_cell_and_key(
    matrix: ModuleType, tmp_path: Path
) -> None:
    cells = _py_cells(
        tmp_path, **{ArchetypeName.PYTHON_APP: _py_cell(pyright="reportFoo = true\n")}
    )
    assert matrix.python_parity_cells(cells) == ["python-app: tool.pyright differs"]


def test_a_missing_or_extra_task_names_cell_and_task(
    matrix: ModuleType, tmp_path: Path
) -> None:
    short = [t for t in PY_TASKS if t != "lint:audit"]
    cells = _py_cells(
        tmp_path,
        **{
            ArchetypeName.PYTHON_APP: _py_cell(tasks=short),
            ArchetypeName.PYTHON_LIB: _py_cell(tasks=[*PY_TASKS, "deploy"]),
        },
    )
    assert matrix.python_parity_cells(cells) == [
        "python-app: task lint:audit missing",
        "python-lib: task deploy extra",
    ]


def test_python_lib_extras_are_allowed_only_there(
    matrix: ModuleType, tmp_path: Path
) -> None:
    extras = {**LIB_EXTRAS, "glob": "tests/*"}
    assert (
        matrix.python_parity_cells(
            _py_cells(
                tmp_path / "a", **{ArchetypeName.PYTHON_LIB: _py_cell(**LIB_EXTRAS)}
            )
        )
        == []
    )
    other = _py_cells(tmp_path / "b", **{ArchetypeName.PYTHON_APP: _py_cell(**extras)})
    assert matrix.python_parity_cells(other) == [
        "python-app: tool.pyright differs",
        "python-app: tool.pytest differs",
        "python-app: dependency-groups.dev differs",
    ]
    # A lib with another extra dev entry is still reported.
    odd = {**LIB_EXTRAS, "dev": LIB_EXTRAS["dev"] + ', "mypy"'}
    cells = _py_cells(tmp_path / "c", **{ArchetypeName.PYTHON_LIB: _py_cell(**odd)})
    assert matrix.python_parity_cells(cells) == [
        "python-lib: dependency-groups.dev differs"
    ]


def test_only_the_tests_glob_spelling_may_differ_in_ruff(
    matrix: ModuleType, tmp_path: Path
) -> None:
    cells = _py_cells(
        tmp_path / "a", **{ArchetypeName.PYTHON_APP: _py_cell(glob="**/tests/*")}
    )
    assert matrix.python_parity_cells(cells) == []
    cells = _py_cells(
        tmp_path / "b", **{ArchetypeName.PYTHON_APP: _py_cell(glob="src/*")}
    )
    assert matrix.python_parity_cells(cells) == ["python-app: tool.ruff differs"]


def test_a_missing_file_or_table_is_a_line(matrix: ModuleType, tmp_path: Path) -> None:
    cells = _py_cells(tmp_path)
    (cells[ArchetypeName.PYTHON_APP] / "tasks" / "python.yml").unlink()
    (cells[ArchetypeName.PYTHON_LIB] / "pyproject.toml").write_text(
        "[project]\nname='x'\n"
    )
    lines = matrix.python_parity_cells(cells)
    assert "python-app: tasks/python.yml missing" in lines
    assert "python-lib: tool.ruff differs" in lines
    assert "python-lib: dependency-groups.dev differs" in lines


def test_main_parity_runs_both_checks(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(matrix, "GOLDENS", tmp_path)
    _matrix_goldens(matrix, tmp_path, _parity_files())
    assert matrix.main(["parity"]) == 0
    # A Python difference alone fails.
    app = next(c.name for c in matrix.CELLS if c.archetype == ArchetypeName.PYTHON_APP)
    _write(tmp_path / "working" / app, _py_cell(pyright="reportFoo = true\n"))
    assert matrix.main(["parity"]) == 1
    assert f"{app}: tool.pyright differs" in capsys.readouterr().out
    # A Node difference alone fails.
    _matrix_goldens(matrix, tmp_path, {**_parity_files(), ".nvmrc": "22\n"})
    assert matrix.main(["parity"]) == 1
    assert ".nvmrc" in capsys.readouterr().out


def test_main_parity_errors_when_a_python_cell_is_missing(
    matrix: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(matrix, "GOLDENS", tmp_path)
    _matrix_goldens(matrix, tmp_path, _parity_files())
    tool = next(
        c.name for c in matrix.CELLS if c.archetype == ArchetypeName.PYTHON_TOOL
    )
    shutil.rmtree(tmp_path / "working" / tool)
    capsys.readouterr()
    assert matrix.main(["parity"]) == 1
    assert (
        f"missing cell: {tmp_path / 'working' / tool} (run task self:golden:render)"
        in capsys.readouterr().err
    )


@pytest.mark.docs
def test_the_policy_names_the_python_check() -> None:
    page = (
        ROOT
        / "docs/specs/epics/E31-E40/E32-render-matrix-and-tests/F32.2-the-render-matrix.md"
    ).read_text(encoding="utf-8")
    policy = page.split("## Template review policy")[1].split("\n## ")[0]
    assert ArchetypeName.PYTHON_TOOL in policy
    assert "tasks/python.yml" in policy


def _named(name: str) -> str:
    return json.dumps(
        {"name": name, "dependencies": {"rxjs": "1"}, "devDependencies": {"nx": "1"}}
    )


def test_parity_ignores_the_root_name_but_checks_it(
    matrix: ModuleType, tmp_path: Path
) -> None:
    lib = _parity_files(**{"package.json": _named("@lib/source")})
    web = _parity_files(**{"package.json": _named("@web/source")})
    lib_dir, web_dir = _cells(tmp_path / "ok", lib, web)
    assert matrix.parity_cells(lib_dir, web_dir) == []

    bad_lib = _parity_files(**{"package.json": _named("@workspace/source")})
    lib_dir, web_dir = _cells(tmp_path / "bad_lib", bad_lib, web)
    assert matrix.parity_cells(lib_dir, web_dir) == ["differs: package.json name (lib)"]

    bad_web = _parity_files(**{"package.json": _named("@workspace/source")})
    lib_dir, web_dir = _cells(tmp_path / "bad_web", lib, bad_web)
    assert matrix.parity_cells(lib_dir, web_dir) == ["differs: package.json name (web)"]

    # `=` in a cell directory name is read as `-`.
    root = tmp_path / "eq"
    _write(root / "a=b", _parity_files(**{"package.json": _named("@a-b/source")}))
    _write(root / "web", web)
    assert matrix.parity_cells(root / "a=b", root / "web") == []

    # No name at all is not reported for it.
    lib_dir, web_dir = _cells(tmp_path / "none", _parity_files(), _parity_files())
    assert matrix.parity_cells(lib_dir, web_dir) == []


@pytest.fixture(scope="module")
def snapshots(matrix: ModuleType) -> dict[str, dict[str, bytes]]:
    return {cell.name: matrix.snapshot_files(cell) for cell in matrix.CELLS}


def _cell(matrix: ModuleType, name: str) -> object:
    return next(c for c in matrix.CELLS if c.name == name)


def test_snapshot_render_starts_no_subprocess(
    matrix: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a subprocess was started")

    monkeypatch.setattr(subprocess, "run", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)
    for cell in matrix.CELLS:
        assert matrix.snapshot_files(cell)


def test_snapshot_files_exclude_run_state(
    matrix: ModuleType, snapshots: dict[str, dict[str, bytes]]
) -> None:
    files = snapshots[ArchetypeName.PYTHON_TOOL]
    for key in files:
        for entry in matrix.SNAPSHOT_EXCLUDED:
            assert key != entry and not key.startswith(entry)
    for kept in (
        CONFIG_PATH.as_posix(),
        "Taskfile.yml",
        ".github/workflows/ci.yml",
    ):
        assert kept in files


def test_snapshot_pins_the_kiln_ref(
    matrix: ModuleType, snapshots: dict[str, dict[str, bytes]]
) -> None:
    config = snapshots[ArchetypeName.PYTHON_TOOL][CONFIG_PATH.as_posix()].decode()
    assert f'ref = "{matrix.SNAPSHOT_REF}"' in config


def test_snapshot_render_is_repeatable(
    matrix: ModuleType, snapshots: dict[str, dict[str, bytes]]
) -> None:
    assert (
        matrix.snapshot_files(_cell(matrix, ArchetypeName.NODE_LIB))
        == snapshots[ArchetypeName.NODE_LIB]
    )


def test_write_snapshots_replaces_each_cell(
    matrix: ModuleType, snapshots: dict[str, dict[str, bytes]], tmp_path: Path
) -> None:
    stale = tmp_path / ArchetypeName.PYTHON_APP / "stale.txt"
    stale.parent.mkdir(parents=True)
    stale.write_text("old")
    matrix.write_snapshots(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(NAMES)
    assert not stale.exists()
    for name in NAMES:
        written = {
            p.relative_to(tmp_path / name).as_posix(): p.read_bytes()
            for p in (tmp_path / name).rglob("*")
            if p.is_file()
        }
        assert written == snapshots[name]


def test_snapshots_main_takes_no_argument(
    matrix: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    assert matrix.main(["snapshots", "x"]) == 2
    assert "snapshots" in capsys.readouterr().err


def test_committed_snapshot_files_are_tracked(matrix: ModuleType) -> None:
    assert matrix.SNAPSHOTS.is_dir()
    # Tracked or untracked-but-not-ignored: only an ignored file is a failure.
    listed = set(
        git(
            ROOT,
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            str(matrix.SNAPSHOTS),
        ).splitlines()
    )
    on_disk = {
        p.relative_to(ROOT).as_posix()
        for p in matrix.SNAPSHOTS.rglob("*")
        if p.is_file()
    }
    assert on_disk
    assert on_disk <= listed


def test_snapshot_diff_names_changed_added_and_removed_files(
    matrix: ModuleType, snapshots: dict[str, dict[str, bytes]], tmp_path: Path
) -> None:
    files = snapshots[ArchetypeName.PYTHON_APP]
    for relative, data in files.items():
        target = tmp_path / ArchetypeName.PYTHON_APP / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    first, second = sorted(files)[:2]
    (tmp_path / ArchetypeName.PYTHON_APP / first).write_bytes(files[first] + b"x")
    (tmp_path / ArchetypeName.PYTHON_APP / second).unlink()
    (tmp_path / ArchetypeName.PYTHON_APP / "extra.txt").write_text("extra")
    assert matrix.snapshot_diff(_cell(matrix, ArchetypeName.PYTHON_APP), tmp_path) == [
        f"changed: python-app/{first}",
        f"added: python-app/{second}",
        "removed: python-app/extra.txt",
    ]


def test_snapshot_diff_is_empty_after_an_update(
    matrix: ModuleType, tmp_path: Path
) -> None:
    matrix.write_snapshots(tmp_path)
    for cell in matrix.CELLS:
        assert matrix.snapshot_diff(cell, tmp_path) == []
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    matrix.write_snapshots(tmp_path)
    after = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert after == before


def test_committed_snapshots_match_a_fresh_render(matrix: ModuleType) -> None:
    lines = [line for cell in matrix.CELLS for line in matrix.snapshot_diff(cell)]
    assert not lines, "\n".join([*lines, matrix.SNAPSHOT_UPDATE])


def test_snapshots_update_task_runs_the_snapshots_command() -> None:
    tasks = YamlUtils.load((ROOT / "tasks" / "self.yml").read_text(encoding="utf-8"))
    assert tasks["tasks"]["snapshots:update"]["cmds"] == [
        "uv run python scripts/golden_matrix.py snapshots"
    ]


def _snapshot_needed(matrix: ModuleType) -> list[str]:
    lib, web = NAMES[5], NAMES[4]
    paths = [f"{n}/{f}" for n in (lib, web) for f in (".gitignore", "tasks/node.yml")]
    return paths + [f"{n}/tasks/python.yml" for n in PY_CELLS]


def test_committed_snapshots_share_their_scaffold(matrix: ModuleType) -> None:
    assert matrix.snapshot_parity() == []


@pytest.mark.parametrize(
    "missing",
    [
        f"{ArchetypeName.NODE_LIB}/.gitignore",
        f"{ArchetypeName.NODE_LIB}/tasks/node.yml",
        f"{NAMES[4]}/.gitignore",
        f"{NAMES[4]}/tasks/node.yml",
        f"{ArchetypeName.PYTHON_APP}/tasks/python.yml",
    ],
)
def test_a_compared_file_missing_from_the_snapshots_is_reported(
    matrix: ModuleType, tmp_path: Path, missing: str
) -> None:
    for relative in _snapshot_needed(matrix):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(matrix.SNAPSHOTS / relative, target)
    assert matrix.snapshot_parity(tmp_path) == []
    (tmp_path / missing).unlink()
    cell, relative = missing.split("/", 1)
    expected = {
        ArchetypeName.NODE_LIB: f"missing in lib: {relative}",
        NAMES[4]: f"missing in web: {relative}",
        ArchetypeName.PYTHON_APP: f"{cell}: {relative} missing",
    }[cell]
    assert expected in matrix.snapshot_parity(tmp_path)


def _clean_yml(
    path: str = "", *, desc: str = "Remove.", extra: str = "", silent: bool = False
) -> str:
    return (
        "version: '3'\ntasks:\n  clean:\n"
        f"    desc: {desc}\n"
        + ("    silent: true\n" if silent else "")
        + f"    cmds:\n      - rm -r .nx{path}\n      - find .\n{extra}"
    )


def _clean_lines(matrix: ModuleType, tmp_path: Path, lib: str, web: str) -> list[str]:
    lib_dir, web_dir = _cells(
        tmp_path,
        _parity_files(**{"tasks/node.yml": lib}),
        _parity_files(**{"tasks/node.yml": web}),
    )
    return matrix.parity_cells(lib_dir, web_dir)


def test_parity_allows_the_web_clean_to_remove_its_dist(
    matrix: ModuleType, tmp_path: Path
) -> None:
    web = _clean_yml(" apps/web/dist", desc="Remove, and dist.")
    assert _clean_lines(matrix, tmp_path, _clean_yml(), web) == []


@pytest.mark.parametrize(
    ("lib", "web"),
    [
        (_clean_yml(), _clean_yml(" apps/other/dist")),
        (_clean_yml(" apps/web/dist"), _clean_yml()),
        (_clean_yml(), _clean_yml(" apps/web/dist", extra="      - echo\n")),
        (_clean_yml(), _clean_yml(" apps/web/dist", silent=True)),
    ],
)
def test_any_other_clean_difference_is_reported(
    matrix: ModuleType, tmp_path: Path, lib: str, web: str
) -> None:
    lines = _clean_lines(matrix, tmp_path, lib, web)
    assert len(lines) == 1 and "tasks/node.yml" in lines[0]


ESLINT_LINE = "  { ignores: ['**/src/app/api/client'] },\n"


def _tooling(*, dev: bool, eslint: str) -> dict[str, str]:
    dependencies = {"nx": "1"}
    if dev:
        dependencies["@hey-api/openapi-ts"] = "1"
    return _parity_files(
        **{
            "package.json": _package({"rxjs": "1"}, dependencies),
            "eslint.config.mjs": f"export default [\n{eslint}];\n",
        }
    )


def test_parity_allows_the_web_api_client_tooling(
    matrix: ModuleType, tmp_path: Path
) -> None:
    plain = _tooling(dev=False, eslint="")
    full = _tooling(dev=True, eslint=ESLINT_LINE)
    lib, web = _cells(tmp_path / "ok", plain, full)
    assert matrix.parity_cells(lib, web) == []
    other = ESLINT_LINE + "  { ignores: ['**/other'] },\n"
    cases = {
        "dev": (_tooling(dev=True, eslint=""), plain, "package.json"),
        "eslint": (
            _tooling(dev=False, eslint=ESLINT_LINE),
            plain,
            "eslint.config.mjs",
        ),
        "second": (plain, _tooling(dev=True, eslint=other), "eslint.config.mjs"),
    }
    for case, (lib_files, web_files, name) in cases.items():
        lib, web = _cells(tmp_path / case, lib_files, web_files)
        assert matrix.parity_cells(lib, web) == [f"differs: {name}"]


def _targeted(*, project: bool) -> dict[str, str]:
    files = _py_cell()
    pyproject = files["pyproject.toml"]
    if not project:
        pyproject = pyproject.replace('[project]\nname = "x"\n\n', "")
    files["pyproject.toml"] = pyproject + '\n[tool.ruff]\ntarget-version = "py314"\n'
    return files


def test_a_virtual_root_may_set_the_ruff_target(
    matrix: ModuleType, tmp_path: Path
) -> None:
    cells = _py_cells(
        tmp_path / "a", **{ArchetypeName.PYTHON_LIB: _targeted(project=False)}
    )
    assert matrix.python_parity_cells(cells) == []
    cells = _py_cells(
        tmp_path / "b", **{ArchetypeName.PYTHON_APP: _targeted(project=True)}
    )
    assert matrix.python_parity_cells(cells) == ["python-app: tool.ruff differs"]


def test_another_task_description_is_still_compared(
    matrix: ModuleType, tmp_path: Path
) -> None:
    node_yml = "version: '3'\ntasks:\n  a:\n    desc: {}\n    cmds: [b]\n"
    lines = _clean_lines(
        matrix, tmp_path, node_yml.format("one"), node_yml.format("two")
    )
    assert lines == ["differs: tasks/node.yml"]


TYPER_BANS = ("typer.Argument", "typer.Option", "typer.Typer")


def _banned(*names: str) -> dict[str, str]:
    files = _py_cell()
    files["pyproject.toml"] += "".join(
        f'\n[tool.ruff.lint.flake8-tidy-imports.banned-api."{name}"]\nmsg = "no"\n'
        for name in names
    )
    return files


def test_python_lib_may_lack_the_typer_bans(matrix: ModuleType, tmp_path: Path) -> None:
    assert matrix.LIB_MISSING_BANS == TYPER_BANS
    full = _banned("shutil.which", *TYPER_BANS)
    short = _banned("shutil.which")
    every = {name: full for name in PY_CELLS}

    def lines(case: str, **changed: dict[str, str]) -> list[str]:
        per_cell = {**every, ArchetypeName.PYTHON_LIB: short, **changed}
        return matrix.python_parity_cells(_py_cells(tmp_path / case, **per_cell))

    assert lines("ok") == []
    assert lines("app", **{ArchetypeName.PYTHON_APP: short}) == [
        "python-app: tool.ruff differs"
    ]
    cases = {
        "other": _banned(),
        "one": _banned("shutil.which", TYPER_BANS[0]),
    }
    for case, lib in cases.items():
        assert lines(case, **{ArchetypeName.PYTHON_LIB: lib}) == [
            "python-lib: tool.ruff differs"
        ]
