"""The commands kiln tells you to run."""

from __future__ import annotations

import shlex

from rn_forge.kiln.utils.advice import force_command


def test_the_command_names_each_path_once() -> None:
    command = force_command("a.yml", "my docs/b.md", "a.yml")

    assert shlex.split(command) == [
        "task",
        "kiln:apply",
        "--",
        "--force",
        "a.yml",
        "--force",
        "my docs/b.md",
    ]
