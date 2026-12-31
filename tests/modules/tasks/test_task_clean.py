"""Each toolchain owns its cleanup task; the root `clean` calls them in order."""

from __future__ import annotations
import pytest
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.tasks import TASKS
from tests.conftest import git, requires, write_config
from tests.modules.tasks.support import (
    RENDER_CELLS,
    _load,
    _node_lib_root,
    _node_root,
    _root,
    _run_task,
    _web_root,
)
from rn_forge.kiln.composition.manager import load as load_config

KEYS = ("workspace:clean", "docs:clean", "node:clean", "python:clean")
FILES = {
    "workspace:clean": "tasks/workspace.yml",
    "docs:clean": "tasks/docs.yml",
    "node:clean": "tasks/node.yml",
    "python:clean": "tasks/python.yml",
}
EXTRA = (
    "\n[tasks]\n"
    '[[tasks.includes]]\nnamespace = "my"\ntaskfile = "tasks/my.yml"\n'
    '[tasks.extra_refs]\nclean = ["my:clean"]\n'
)


def _render_cell(tmp_path: Path, archetype: str, extra: str) -> Path:
    if archetype == ArchetypeName.DOCS_SITE:
        write_config(tmp_path, archetype, sonar=False, release="none", docs_extra=EXTRA)
        return tmp_path
    if archetype in (
        ArchetypeName.PYTHON_WEB_API,
        ArchetypeName.PYTHON_WEB_APP,
    ):
        return _web_root(tmp_path, archetype, "fastapi", extra=f"{extra}\n{EXTRA}")
    return _root(tmp_path, archetype, extra=EXTRA)


@pytest.mark.parametrize(
    ("archetype", "extra"), [*RENDER_CELLS, (ArchetypeName.DOCS_SITE, "")]
)
def test_root_clean_runs_extra_refs_first_and_python_last(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    root = _render_cell(tmp_path, archetype, extra)
    rendered = {a.path: a.content for a in TASKS.artifacts(load_config(root), root)}
    cmds = YamlUtils.load(rendered["Taskfile.yml"])["tasks"]["clean"]["cmds"]
    node = "node:clean" in {c["task"] for c in cmds if "task" in c}
    refs = [c["task"] for c in cmds if "task" in c]
    expected = [
        "my:clean",
        "workspace:clean",
        "docs:clean",
        *(["node:clean"] if node else []),
        "python:clean",
    ]
    assert refs == expected
    assert node == (archetype == ArchetypeName.NODE_LIB or "angular" in extra)


def _cmds(root: Path, key: str) -> list[str]:
    return _load(root, FILES[key])["tasks"]["clean"]["cmds"]


@pytest.mark.parametrize("key", KEYS)
def test_each_clean_override_replaces_only_its_own_task(
    tmp_path: Path, key: str
) -> None:
    plain = _node_root(tmp_path / "plain")
    cycle.apply(plain)
    mine = _node_root(
        tmp_path / "mine",
        extra=f'\n[tasks]\n[tasks.command_overrides]\n"{key}" = "echo mine"\n',
    )
    cycle.apply(mine)
    for other in KEYS:
        if other == key:
            assert _cmds(mine, other) == ["echo mine"]
        else:
            assert _cmds(mine, other) == _cmds(plain, other)


def test_a_node_clean_override_is_refused_without_node(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        extra='\n[tasks]\n[tasks.command_overrides]\n"node:clean" = "echo hi"\n',
    )
    with pytest.raises(AppException, match="node:clean") as err:
        TASKS.artifacts(load_config(root), root)
    assert "python:clean" in str(err.value)


PROMPT = (
    "Remove build outputs, caches and the installed environments? Run task setup after."
)
NODE_CMDS = [
    "rm -rf .nx coverage .angular",
    "find . -name node_modules -type d -prune -exec rm -rf {} +",
]
WEB_CMDS = [
    "rm -rf .nx coverage .angular apps/web/dist",
    NODE_CMDS[1],
]


@requires("task")
@pytest.mark.network
@pytest.mark.slow
def test_clean_removes_everything_regenerable_in_a_python_lib(
    rendered_copy: Callable[..., Path],
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_LIB)
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "init")
    assert _run_task(root, "setup").returncode == 0
    assert _run_task(root, "build").returncode == 0
    site = load_config(root).docs_site_dir
    for name in (
        ".uv-cache",
        ".tmp",
        ".pytest_cache",
        ".ruff_cache",
        ".import_linter_cache",
        site,
    ):
        (root / name).mkdir(parents=True, exist_ok=True)
        (root / name / "x").write_text("x", encoding="utf-8")
    (root / "coverage.xml").write_text("x", encoding="utf-8")
    result = _run_task(root, "clean", "--yes")
    assert result.returncode == 0, result.stderr
    gone = [
        ".venv",
        ".uv-cache",
        "dist",
        "build",
        ".tmp",
        site,
        ".pytest_cache",
        ".ruff_cache",
        ".import_linter_cache",
        "coverage.xml",
    ]
    for name in gone:
        assert not (root / name).exists(), name
    assert not list(root.rglob("__pycache__"))
    for tracked in git(root, "ls-files").splitlines():
        assert (root / tracked).exists(), tracked
    assert _run_task(root, "setup").returncode == 0
    bin_dir = Path(sys.executable).parent
    result = _run_task(
        root,
        "validate",
        f"KILN={bin_dir / 'kiln'}",
        f"DEVOPS={bin_dir / 'kiln-devops'}",
    )
    assert result.returncode == 0, result.stderr


@requires("task")
def test_clean_without_an_answer_removes_nothing(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    for name in ("dist/x", ".venv/x"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x", encoding="utf-8")
    result = _run_task(root, "clean")
    assert result.returncode != 0
    assert (root / "dist/x").exists()
    assert (root / ".venv/x").exists()


def test_clean_asks_before_it_removes(tmp_path: Path) -> None:
    root = _root(tmp_path)
    rendered = {a.path: a.content for a in TASKS.artifacts(load_config(root), root)}
    tasks = YamlUtils.load(rendered["Taskfile.yml"])["tasks"]
    assert tasks["clean"]["prompt"] == PROMPT
    assert [n for n, t in tasks.items() if "prompt" in t] == ["clean"]


def test_node_clean_removes_the_node_outputs(tmp_path: Path) -> None:
    lib = _node_lib_root(tmp_path / "lib")
    app = _node_root(tmp_path / "app")
    cycle.apply(lib)
    cycle.apply(app)
    assert _cmds(lib, "node:clean") == NODE_CMDS
    assert _cmds(app, "node:clean") == WEB_CMDS


def test_node_clean_removes_exactly_the_node_paths(tmp_path: Path) -> None:
    app = _node_root(tmp_path / "app")
    cycle.apply(app)
    tree = tmp_path / "tree"
    gone = [
        ".nx/x",
        "coverage/x",
        ".angular/x",
        "apps/web/dist/x",
        "node_modules/a/x",
        "packages/p/node_modules/b/x",
        "apps/web/node_modules/c/x",
    ]
    kept = [
        "keep.txt",
        "packages/p/keep.txt",
        "apps/web/keep.txt",
        "apps/web/src/main.ts",
    ]
    for name in [*gone, *kept]:
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_text("x", encoding="utf-8")
    for cmd in _cmds(app, "node:clean"):
        subprocess.run(cmd, shell=True, cwd=tree, check=True)
    for name in gone:
        assert not (tree / name).exists(), name
    for name in kept:
        assert (tree / name).exists(), name


def test_clean_documents_the_prompt_and_the_setup_after(tmp_path: Path) -> None:
    root = _root(tmp_path)
    cycle.apply(root)
    desc = _load(root, "Taskfile.yml")["tasks"]["clean"]["desc"]
    for word in ("installed environments", "asking", "task setup"):
        assert word in desc
    guide = (root / "docs/guides/development.md").read_text(encoding="utf-8")
    assert "--yes" in guide
    assert "task setup" in guide
