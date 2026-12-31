"""The test session, and the shared builds, must not inherit CI's UV_LOCKED."""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
import tests.conftest as conftest
from tests.conftest import SESSION_ENV, requires
from rn_forge.kiln.constants import ArchetypeName


def test_uv_locked_is_not_inherited() -> None:
    assert "UV_LOCKED" not in os.environ
    out = subprocess.run(
        [sys.executable, "-c", "import os; print('UV_LOCKED' in os.environ)"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip() == "False"


def test_the_session_snapshot_has_no_uv_locked() -> None:
    assert "UV_LOCKED" not in SESSION_ENV


def test_a_shared_build_runs_without_uv_locked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[dict[str, str]] = []
    monkeypatch.setattr(
        conftest, "new_repo", lambda *_args, **_kwargs: seen.append(dict(os.environ))
    )
    conftest._render(tmp_path, ArchetypeName.PYTHON_WEB_APP)
    assert len(seen) == 1
    assert "UV_LOCKED" not in seen[0]


def test_the_session_never_prunes_the_uv_cache() -> None:
    assert os.environ["KILN_SKIP_PRUNE"] == "1"
    assert SESSION_ENV["KILN_SKIP_PRUNE"] == "1"


def test_the_session_has_no_coverage_file() -> None:
    assert "COVERAGE_FILE" not in os.environ
    assert "COVERAGE_FILE" not in SESSION_ENV


def _cleanup(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)
    for suffix in (".done", ".lock"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)


def test_shared_build_builds_once(shared_build) -> None:
    name = f"probe-{uuid.uuid4().hex}"
    calls: list[Path] = []

    def build(path: Path) -> None:
        calls.append(path)
        (path / "x").write_text("x", encoding="utf-8")

    path = shared_build(name, build)
    try:
        assert shared_build(name, build) == path
        assert (path / "x").is_file()
        assert len(calls) == 1
    finally:
        _cleanup(path)


def test_xdist_workers_share_the_parent_basetemp(
    shared_build, tmp_path_factory: pytest.TempPathFactory, monkeypatch
) -> None:
    def build(path: Path) -> None:
        (path / "x").write_text("x", encoding="utf-8")

    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    first = shared_build(f"probe-{uuid.uuid4().hex}", build)
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    second = shared_build(f"probe-{uuid.uuid4().hex}", build)
    try:
        assert first.parent.parent == tmp_path_factory.getbasetemp().parent
        assert second.parent.parent == tmp_path_factory.getbasetemp()
    finally:
        _cleanup(first)
        _cleanup(second)


def test_an_unmarked_test_may_not_wait_for_a_shared_node_build(
    shared_build,
) -> None:
    with pytest.raises(pytest.fail.Exception, match="Mark this test `slow`"):
        shared_build(ArchetypeName.NODE_LIB, lambda _path: None)


def test_only_the_nx_archetypes_are_shared(rendered) -> None:
    assert "shared" not in rendered(ArchetypeName.PYTHON_LIB).parts


@requires("pnpm")
@pytest.mark.network
@pytest.mark.slow
def test_nx_archetypes_use_the_shared_build(rendered) -> None:
    assert "shared" in rendered(ArchetypeName.NODE_LIB).parts
    assert "shared" in rendered(ArchetypeName.PYTHON_WEB_APP).parts


def test_no_unmarked_which_skip() -> None:
    needle = "shutil." + "which("
    tests = Path(__file__).parents[1]
    offenders = [
        str(path.relative_to(tests))
        for path in sorted(tests.rglob("*.py"))
        if "fixtures" not in path.relative_to(tests).parts
        and path.name != "conftest.py"
        and needle in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_requires_marks_and_skips(monkeypatch) -> None:
    monkeypatch.delenv("CI", raising=False)
    missing = requires("kiln-no-such-tool")
    names = [mark.name for mark in missing]
    assert "requires_tool" in names
    skip = next(mark for mark in missing if mark.name == "skipif")
    assert skip.args[0] is True


@pytest.mark.parametrize(
    ("failures", "calls", "reached"), [(3, 3, False), (1, 2, True)]
)
def test_the_network_is_tried_three_times(
    monkeypatch: pytest.MonkeyPatch, failures: int, calls: int, reached: bool
) -> None:
    seen: list[object] = []

    def connect(address: object, **_kwargs: object) -> SimpleNamespace:
        seen.append(address)
        if len(seen) <= failures:
            raise OSError("unreachable")
        return SimpleNamespace(close=lambda: None)

    monkeypatch.setattr(socket, "create_connection", connect)
    monkeypatch.setattr(time, "sleep", lambda _seconds: None)
    assert conftest._reachable() is reached
    assert len(seen) == calls


def test_an_unreachable_network_stops_a_ci_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("KILN_TEST_OFFLINE", "0")
    monkeypatch.delenv("KILN_TEST_OFFLINE")
    monkeypatch.setattr(conftest, "_reachable", lambda: False)
    host, _port = conftest._probe_address()
    with pytest.raises(pytest.UsageError) as raised:
        conftest.pytest_configure(SimpleNamespace())
    assert "KILN_TEST_OFFLINE" in str(raised.value)
    assert host in str(raised.value)
    assert "KILN_TEST_OFFLINE" not in os.environ


def test_an_unreachable_network_skips_outside_ci(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("KILN_TEST_OFFLINE", "0")
    monkeypatch.delenv("KILN_TEST_OFFLINE")
    monkeypatch.setattr(conftest, "_reachable", lambda: False)
    conftest.pytest_configure(SimpleNamespace())
    assert os.environ["KILN_TEST_OFFLINE"] == "1"
    # monkeypatch does not undo what the code set
    monkeypatch.delenv("KILN_TEST_OFFLINE")


def test_offline_set_by_hand_is_kept_in_ci(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("KILN_TEST_OFFLINE", "1")
    monkeypatch.setattr(conftest, "_reachable", lambda: calls.append(True))
    conftest.pytest_configure(SimpleNamespace())
    assert os.environ["KILN_TEST_OFFLINE"] == "1"
    assert calls == []


@pytest.mark.parametrize("tool", ["pnpm", "kiln-no-such-tool"])
def test_a_missing_tool_fails_its_test_in_ci(
    monkeypatch: pytest.MonkeyPatch, tool: str
) -> None:
    monkeypatch.setenv("CI", "1")
    monkeypatch.setattr(shutil, "which", lambda _tool: None)
    marks = {mark.name: mark for mark in requires(tool)}
    assert marks["missing_tool"].args == (tool,)
    assert "skipif" not in marks or not marks["skipif"].args[0]
    item = SimpleNamespace(
        get_closest_marker=lambda name: marks[name].mark if name in marks else None
    )
    with pytest.raises(pytest.fail.Exception, match=tool):
        conftest.pytest_runtest_setup(item)


@pytest.mark.parametrize("tool", ["pnpm", "kiln-no-such-tool"])
def test_a_missing_tool_skips_outside_ci(
    monkeypatch: pytest.MonkeyPatch, tool: str
) -> None:
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(shutil, "which", lambda _tool: None)
    marks = {mark.name: mark for mark in requires(tool)}
    assert marks["skipif"].args[0] is True
    assert "missing_tool" not in marks


def _tests_py_files() -> list[Path]:
    tests = Path(__file__).parents[1]
    return [
        path
        for path in sorted(tests.rglob("*.py"))
        if "fixtures" not in path.relative_to(tests).parts
    ]


def test_no_test_loads_another_by_path() -> None:
    needle = "spec_from_file_" + "location"
    tests = Path(__file__).parents[1]
    offenders = [
        str(path.relative_to(tests))
        for path in _tests_py_files()
        if path.name
        not in (
            "test_conftest.py",
            "test_golden_matrix.py",
            "test_golden_matrix_run.py",
            "test_changelog_check.py",
            "test_adr_length_check.py",
            "test_docs_facts.py",
        )
        and needle in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_check_tests_use_the_registry() -> None:
    call = re.compile(r"\b\w+\.check\(")
    tests = Path(__file__).parents[1]
    offenders = [
        str(path.relative_to(tests))
        for path in sorted((tests / "modules").glob("*/checks/*.py"))
        if path.name != "test_pin.py" and call.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_no_test_file_over_1200_lines() -> None:
    tests = Path(__file__).parents[1]
    offenders = [
        str(path.relative_to(tests))
        for path in _tests_py_files()
        if len(path.read_text(encoding="utf-8").splitlines()) > 1200
    ]
    assert offenders == []


def test_no_story_banners() -> None:
    banner = re.compile(r"^# S\d", re.MULTILINE)
    tests = Path(__file__).parents[1]
    offenders = [
        str(path.relative_to(tests))
        for path in _tests_py_files()
        if banner.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_a_nested_pytest_gets_a_temp_root_inside_this_session(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    out = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os; print(os.environ.get('PYTEST_DEBUG_TEMPROOT', ''))",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    root = out.stdout.strip()
    assert root, "PYTEST_DEBUG_TEMPROOT is not set"
    assert Path(root).is_relative_to(tmp_path_factory.getbasetemp())
    assert SESSION_ENV["PYTEST_DEBUG_TEMPROOT"] == root


def test_a_rendered_copy_leaves_node_modules_behind(tmp_path: Path) -> None:
    source = tmp_path / "source"
    for name in ("node_modules/a/index.js", "apps/web/node_modules/b.js", "src/c.py"):
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    shutil.copytree(source, tmp_path / "copy", ignore=conftest.IGNORE)
    copied = sorted(
        path.relative_to(tmp_path / "copy").as_posix()
        for path in (tmp_path / "copy").rglob("*")
        if path.is_file()
    )
    assert copied == ["src/c.py"]


def test_generated_repositories_share_one_uv_cache() -> None:
    cache = os.environ["UV_CACHE_DIR"]
    assert Path(cache).is_absolute()
    assert SESSION_ENV["UV_CACHE_DIR"] == cache


def test_a_passing_test_leaves_no_files(pytestconfig: pytest.Config) -> None:
    assert pytestconfig.getini("tmp_path_retention_policy") == "failed"
