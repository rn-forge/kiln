"""The one place `kiln-devops` starts a process."""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TextIO


def run(
    command: Sequence[str],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    capture: bool = False,
    check: bool = False,
    stdout: TextIO | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run *command*; `env`, when given, replaces the environment."""
    return subprocess.run(
        list(command),
        cwd=cwd,
        env=env,
        capture_output=capture,
        check=check,
        text=True,
        stdout=stdout,
    )
