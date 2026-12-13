"""`nx`: the workspace read from one Nx call."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from rn_forge.kiln.devops import nx, proc


def _graph(**projects: tuple[str, list[str]]) -> str:
    nodes = {
        name: {"data": {"root": root, "targets": dict.fromkeys(targets, {})}}
        for name, (root, targets) in projects.items()
    }
    return json.dumps({"graph": {"nodes": nodes}})


def _serve(monkeypatch: pytest.MonkeyPatch, stdout: str) -> list[tuple[Any, ...]]:
    calls: list[tuple[Any, ...]] = []

    def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append((command, kwargs["cwd"]))
        return subprocess.CompletedProcess(command, 0, stdout=stdout)

    monkeypatch.setattr(proc, "run", run)
    return calls


def test_workspace_asks_nx_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _serve(
        monkeypatch,
        _graph(core=("libs/core", ["build"]), app=("apps/app", ["build", "serve"])),
    )
    assert nx.workspace(tmp_path) == {
        "core": nx.Project("libs/core", frozenset({"build"})),
        "app": nx.Project("apps/app", frozenset({"build", "serve"})),
    }
    assert calls == [(["pnpm", "exec", "nx", "graph", "--file=stdout"], tmp_path)]


def test_packages_skips_projects_without_a_name_and_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _serve(
        monkeypatch,
        _graph(a=("libs/a", []), b=("libs/b", []), c=("libs/c", [])),
    )
    (tmp_path / "libs/a").mkdir(parents=True)
    (tmp_path / "libs/a/package.json").write_text(
        json.dumps({"name": "@x/a", "version": "1.0.0"})
    )
    (tmp_path / "libs/b").mkdir(parents=True)
    (tmp_path / "libs/c").mkdir(parents=True)
    (tmp_path / "libs/c/package.json").write_text(json.dumps({"name": "@x/c"}))
    assert nx.packages(tmp_path) == {"@x/a": nx.Package("@x/a", "libs/a", "1.0.0")}
