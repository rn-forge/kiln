"""A stored Nx result is used only under the Node major that made it."""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from rn_forge.kiln.constants import ArchetypeName
from tests.conftest import git, requires


@requires("pnpm")
@pytest.mark.network
@pytest.mark.slow
def test_a_result_from_another_node_major_is_not_used(
    tmp_path: Path, rendered: Callable[[str], Path]
) -> None:
    repo = rendered(ArchetypeName.PYTHON_WEB_APP)  # shared, so only read
    named = json.loads((repo / "nx.json").read_text(encoding="utf-8"))["namedInputs"]

    workspace = tmp_path / "a"
    (workspace / "p").mkdir(parents=True)
    (workspace / "nx.json").write_text(
        json.dumps({"analytics": False, "namedInputs": named}), encoding="utf-8"
    )
    (workspace / "package.json").write_text(
        '{"name": "r", "private": true}', encoding="utf-8"
    )
    (workspace / ".gitignore").write_text("node_modules\n.nx\n", encoding="utf-8")
    target = {
        "executor": "nx:run-commands",
        "cache": True,
        "inputs": ["default"],
        "options": {"command": "true"},
    }
    (workspace / "p/project.json").write_text(
        json.dumps({"name": "p", "targets": {"work": target}}), encoding="utf-8"
    )
    git(workspace, "init", "-q")
    git(workspace, "add", ".")
    git(
        workspace,
        "-c",
        "user.name=x",
        "-c",
        "user.email=x@x",
        "commit",
        "-qm",
        "initial",
    )
    (workspace / "node_modules").symlink_to(repo / "node_modules")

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
    # The real program, which the stand-ins below do not shadow.
    node = subprocess.run(
        ["node", "-p", "process.execPath"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    for major in ("24", "26"):
        stand_in = tmp_path / f"v{major}" / "node"
        stand_in.parent.mkdir()
        stand_in.write_text(f"#!/bin/sh\necho {major}\n", encoding="utf-8")
        stand_in.chmod(0o755)

    def work(major: str) -> str:
        path = f"{tmp_path / f'v{major}'}{os.pathsep}{os.environ['PATH']}"
        result = subprocess.run(
            [node, "node_modules/nx/dist/bin/nx.js", "run", "p:work"],
            cwd=workspace,
            env={**env, "PATH": path},
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    for major, hits in (("24", 0), ("24", 1), ("26", 0), ("24", 1)):
        output = work(major)
        assert f"{hits}/1 hit" in output, f"under Node {major}:\n{output}"
