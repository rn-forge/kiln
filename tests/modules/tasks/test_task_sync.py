"""`sync` re-installs from the locks and prunes the caches; `setup` is `sync` plus its own refs."""

from __future__ import annotations
import json
import os
import subprocess
import sys
import pytest
from pathlib import Path
from collections.abc import Callable
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.tasks import TASKS
from tests.conftest import git, requires, write_config
from tests.modules.tasks.support import (
    PNPM_ECHO,
    RENDER_CELLS,
    _load,
    _node_lib_root,
    _node_root,
    _root,
    _run_task,
    _web_root,
)
from rn_forge.kiln.composition.manager import load as load_config

EXTRA = (
    "\n[tasks]\n"
    '[[tasks.includes]]\nnamespace = "my"\ntaskfile = "tasks/my.yml"\n'
    '[tasks.extra_refs]\nsetup = ["my:once"]\nsync = ["my:prune"]\n'
)
PRUNE = {"cmd": "uv cache prune", "if": '[ -z "${KILN_SKIP_PRUNE:-}" ]'}
CELLS = [*RENDER_CELLS, (ArchetypeName.DOCS_SITE, "")]


def _render_cell(tmp_path: Path, archetype: str, extra: str, refs: str = "") -> Path:
    if archetype == ArchetypeName.DOCS_SITE:
        write_config(tmp_path, archetype, sonar=False, release="none", docs_extra=refs)
        return tmp_path
    if archetype in (ArchetypeName.PYTHON_WEB_API, ArchetypeName.PYTHON_WEB_APP):
        return _web_root(tmp_path, archetype, "fastapi", extra=f"{extra}\n{refs}")
    return _root(tmp_path, archetype, extra=refs)


def _root_tasks(root: Path) -> dict:
    rendered = {a.path: a.content for a in TASKS.artifacts(load_config(root), root)}
    return YamlUtils.load(rendered["Taskfile.yml"])["tasks"]


def _refs(tasks: dict, verb: str) -> list[str]:
    return [c["task"] for c in tasks[verb]["cmds"] if "task" in c]


@pytest.mark.parametrize(("archetype", "extra"), CELLS)
def test_every_archetype_renders_a_root_sync(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    tasks = _root_tasks(_render_cell(tmp_path, archetype, extra))
    node = archetype == ArchetypeName.NODE_LIB or "angular" in extra
    assert _refs(tasks, "sync") == ["python:sync", *(["node:sync"] if node else [])]
    assert _refs(tasks, "setup") == ["sync"]


@pytest.mark.parametrize(("archetype", "extra"), CELLS)
def test_setup_runs_sync_then_its_extra_refs(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    tasks = _root_tasks(_render_cell(tmp_path, archetype, extra, EXTRA))
    assert _refs(tasks, "setup") == ["sync", "my:once"]


@pytest.mark.parametrize(("archetype", "extra"), CELLS)
def test_sync_accepts_extra_refs(tmp_path: Path, archetype: str, extra: str) -> None:
    tasks = _root_tasks(_render_cell(tmp_path, archetype, extra, EXTRA))
    assert _refs(tasks, "sync")[-1] == "my:prune"


@pytest.mark.parametrize(("archetype", "extra"), RENDER_CELLS)
def test_sync_in_a_fresh_clone_does_what_setup_does(
    tmp_path: Path, archetype: str, extra: str
) -> None:
    plain = _root_tasks(_render_cell(tmp_path / "plain", archetype, extra))
    mine = _root_tasks(_render_cell(tmp_path / "mine", archetype, extra, EXTRA))
    assert _refs(plain, "setup") == ["sync"]
    assert _refs(mine, "setup")[:-1] == _refs(plain, "setup")


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB]
)
def test_python_sync_installs_then_prunes(tmp_path: Path, archetype: str) -> None:
    root = _root(tmp_path, archetype)
    cycle.apply(root)
    cmds = _load(root, "tasks/python.yml")["tasks"]["sync"]["cmds"]
    assert cmds == [{"task": "install"}, PRUNE]


@pytest.mark.parametrize(
    ("archetype", "backend"),
    [
        (ArchetypeName.PYTHON_WEB_API, "fastapi"),
        (ArchetypeName.PYTHON_WEB_APP, "fastapi"),
    ],
)
def test_python_sync_installs_then_prunes_in_the_web_cells(
    tmp_path: Path, archetype: str, backend: str
) -> None:
    extra = 'frontend = "angular"' if archetype == ArchetypeName.PYTHON_WEB_APP else ""
    root = _web_root(tmp_path, archetype, backend, extra=extra)
    cycle.apply(root)
    cmds = _load(root, "tasks/python.yml")["tasks"]["sync"]["cmds"]
    assert cmds == [{"task": "install"}, PRUNE]


@requires("task")
def test_an_install_override_runs_from_sync(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        extra='\n[tasks]\n[tasks.command_overrides]\n"python:install" = "echo overridden-install"\n',
    )
    cycle.apply(root)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text(f"#!/bin/sh\n{PNPM_ECHO}\n", encoding="utf-8")
    uv.chmod(0o755)
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "KILN_SKIP_PRUNE": "",
    }
    result = _run_task(root, "sync", env=env)
    assert result.returncode == 0, result.stderr
    assert "overridden-install" in result.stdout
    assert result.stdout.index("overridden-install") < result.stdout.index(
        "<cache><prune>"
    )


@requires("task")
def test_sync_prunes_unless_kiln_skips_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _root(
        tmp_path,
        extra='\n[tasks]\n[tasks.command_overrides]\n"python:install" = "echo overridden-install"\n',
    )
    cycle.apply(root)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text(f"#!/bin/sh\n{PNPM_ECHO}\n", encoding="utf-8")
    uv.chmod(0o755)
    monkeypatch.delenv("KILN_SKIP_PRUNE", raising=False)
    path = {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    for extra, pruned in (
        ({}, True),
        ({"KILN_SKIP_PRUNE": ""}, True),
        ({"KILN_SKIP_PRUNE": "1"}, False),
    ):
        result = _run_task(root, "sync", env={**path, **extra})
        assert result.returncode == 0, result.stderr
        assert ("<cache><prune>" in result.stdout) is pruned, extra


@pytest.mark.parametrize("make", [_node_lib_root, _node_root])
def test_node_sync_installs_then_stops_the_nx_daemon(
    tmp_path: Path, make: Callable[[Path], Path]
) -> None:
    root = make(tmp_path)
    cycle.apply(root)
    cmds = _load(root, "tasks/node.yml")["tasks"]["sync"]["cmds"]
    assert cmds == [{"task": "install"}, "pnpm exec nx reset --only-daemon"]


@requires("pnpm")
@pytest.mark.network
@pytest.mark.slow
def test_node_sync_keeps_the_nx_cache_of_every_worktree(
    tmp_path: Path, rendered: Callable[[str], Path]
) -> None:
    repo = rendered(ArchetypeName.PYTHON_WEB_APP)  # shared, so only read
    last = _load(repo, "tasks/node.yml")["tasks"]["sync"]["cmds"][-1]
    assert last.startswith("pnpm exec nx ")
    reset = last.removeprefix("pnpm exec nx ").split()

    a, b = tmp_path / "a", tmp_path / "b"
    (a / "p").mkdir(parents=True)
    (a / "nx.json").write_text('{"analytics": false}', encoding="utf-8")
    (a / "package.json").write_text('{"name": "r", "private": true}', encoding="utf-8")
    (a / ".gitignore").write_text("node_modules\n.nx\n", encoding="utf-8")
    target = {
        "executor": "nx:run-commands",
        "cache": True,
        "options": {"command": "true"},
    }
    (a / "p/project.json").write_text(
        json.dumps({"name": "p", "targets": {"work": target}}), encoding="utf-8"
    )
    git(a, "init", "-q")
    git(a, "add", ".")
    git(a, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "initial")
    git(a, "worktree", "add", "-q", "../b")
    for worktree in (a, b):
        (worktree / "node_modules").symlink_to(repo / "node_modules")

    # A home of its own, so the developer's Nx cache is never touched.
    home = tmp_path / "home"
    home.mkdir()  # Nx shares its cache only under a home that exists
    env = {
        **os.environ,
        "HOME": str(home),
        "NX_NATIVE_FILE_CACHE_DIRECTORY": str(tmp_path / "native"),
        "NX_DAEMON": "false",
        "NX_NO_CLOUD": "true",
        "NX_TUI": "false",
    }

    def nx(cwd: Path, *args: str) -> str:
        result = subprocess.run(
            ["node", "node_modules/nx/dist/bin/nx.js", *args],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    nx(a, "run", "p:work")
    nx(b, *reset)
    assert "1/1 hit" in nx(a, "run", "p:work")


@requires("task")
@pytest.mark.network
@pytest.mark.slow
def test_sync_trims_a_python_lib_to_its_lock(
    rendered_copy: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    # A cache of its own, so the prune under test waits on nobody.
    monkeypatch.setenv("UV_CACHE_DIR", ".uv-cache")
    monkeypatch.setenv("KILN_SKIP_PRUNE", "")
    root = rendered_copy(ArchetypeName.PYTHON_LIB)
    assert not (root / ".venv").exists()
    result = _run_task(root, "setup")
    assert result.returncode == 0, result.stderr
    site = next((root / ".venv").glob("lib/python*/site-packages"))
    info = site / "kiln_test_stray-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: kiln-test-stray\nVersion: 1.0\n",
        encoding="utf-8",
    )
    (info / "INSTALLER").write_text("uv\n", encoding="utf-8")
    module = site / "kiln_test_stray.py"
    module.write_text("", encoding="utf-8")
    (info / "RECORD").write_text(
        "kiln_test_stray.py,,\n"
        "kiln_test_stray-1.0.dist-info/METADATA,,\n"
        "kiln_test_stray-1.0.dist-info/INSTALLER,,\n"
        "kiln_test_stray-1.0.dist-info/RECORD,,\n",
        encoding="utf-8",
    )
    stale = root / ".uv-cache/wheels-v0/stale"
    stale.mkdir(parents=True)
    (stale / "file").write_text("x", encoding="utf-8")
    archive = next((root / ".uv-cache").glob("archive-v*")) / "0000kilnteststray"
    archive.mkdir()
    (archive / "file").write_text("x", encoding="utf-8")

    result = _run_task(root, "sync")
    assert result.returncode == 0, result.stderr
    assert not info.exists()
    assert not module.exists()
    assert not stale.exists()
    assert not archive.exists()

    git(root, "init", "-q")
    git(root, "add", ".")
    bin_dir = Path(sys.executable).parent
    result = _run_task(
        root,
        "validate",
        f"KILN={bin_dir / 'kiln'}",
        f"DEVOPS={bin_dir / 'kiln-devops'}",
        env={"UV_OFFLINE": "1"},
    )
    assert result.returncode == 0, result.stderr
