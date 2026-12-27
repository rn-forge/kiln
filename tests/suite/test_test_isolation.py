"""The suite gives the same result on any machine."""

import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import _no_network

ROOT = Path(__file__).resolve().parents[2]

PROBE = """
import os


def test_the_variables_are_gone():
    assert "VIRTUAL_ENV" not in os.environ
    assert "NX_WORKSPACE_ROOT_PATH" not in os.environ
"""


def test_the_shell_environment_does_not_leak(tmp_path: Path) -> None:
    probe = tmp_path / "test_probe.py"
    probe.write_text(PROBE, encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:randomly",
            "-p",
            "tests.conftest",
            "--rootdir",
            str(tmp_path),
            "-c",
            "/dev/null",
            str(probe),
            "-q",
        ],
        env={
            **os.environ,
            "VIRTUAL_ENV": "x",
            "NX_WORKSPACE_ROOT_PATH": "y",
            "KILN_TEST_OFFLINE": "1",
        },
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_offline_mode_blocks_an_unmarked_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KILN_TEST_OFFLINE", "1")
    request = type(
        "Request",
        (),
        {"node": type("Node", (), {"get_closest_marker": lambda *_: None})()},
    )()
    _no_network.__wrapped__(request, monkeypatch)
    with pytest.raises(OSError, match="network"):
        socket.create_connection(("192.0.2.1", 443), timeout=2)
