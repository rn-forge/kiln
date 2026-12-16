"""Each toolchain owns its cleanup task; the root `clean` calls them in order."""

from __future__ import annotations
import pytest
from pathlib import Path
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.core import cycle
from rn_forge.kiln.modules.tasks import TASKS
from tests.conftest import requires, write_config
from tests.modules.tasks.support import (
    RENDER_CELLS,
    _load,
    _node_lib_root,
    _node_root,
    _root,
    _run_task,
    _web_root,
)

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
    rendered = {a.path: a.content for a in TASKS.artifacts(KilnConfig.load(root), root)}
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
        TASKS.artifacts(KilnConfig.load(root), root)
    assert "python:clean" in str(err.value)


@requires("task")
def test_clean_removes_the_same_paths_in_a_python_lib(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_LIB)
    cycle.apply(root)
    gone = [
        "dist",
        "build",
        ".tmp",
        KilnConfig.load(root).docs_site_dir,
        ".pytest_cache",
        ".ruff_cache",
        ".uv-cache",
        ".import_linter_cache",
        "pkg/__pycache__",
    ]
    for name in gone:
        (root / name).mkdir(parents=True)
    (root / "coverage.xml").write_text("x", encoding="utf-8")
    (root / "keep.txt").write_text("x", encoding="utf-8")
    (root / ".venv/x/__pycache__").mkdir(parents=True)
    result = _run_task(root, "clean")
    assert result.returncode == 0, result.stderr
    for name in [*gone, "coverage.xml"]:
        assert not (root / name).exists(), name
    assert (root / "keep.txt").exists()
    assert (root / ".venv/x/__pycache__").exists()


def test_node_clean_removes_the_nx_cache_and_the_web_dist(tmp_path: Path) -> None:
    lib = _node_lib_root(tmp_path / "lib")
    app = _node_root(tmp_path / "app")
    cycle.apply(lib)
    cycle.apply(app)
    assert _cmds(lib, "node:clean") == ["rm -rf .nx"]
    assert _cmds(app, "node:clean") == ["rm -rf .nx apps/web/dist"]
    for root in (lib, app):
        for key in KEYS:
            if key != "node:clean" and (root / FILES[key]).exists():
                assert not any(".nx" in c for c in _cmds(root, key))
