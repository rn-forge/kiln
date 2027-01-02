"""`proc.run`: the one place `kiln-devops` starts a process."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

from rn_forge.kiln.devops import proc


def test_run_captures_text_output() -> None:
    result = proc.run([sys.executable, "-c", "print('hi')"], capture=True)
    assert result.stdout == "hi\n"


def test_run_raises_when_checked() -> None:
    command = [sys.executable, "-c", "raise SystemExit(3)"]
    with pytest.raises(subprocess.CalledProcessError):
        proc.run(command, check=True)
    assert proc.run(command, check=False).returncode == 3


def test_env_replaces_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", "/somewhere")
    result = proc.run(
        [sys.executable, "-c", "import os; print(os.environ.get('HOME'))"],
        env={"ONLY": "1", "PATH": os.environ["PATH"]},
        capture=True,
    )
    assert result.stdout == "None\n"
