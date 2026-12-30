"""Starting a subprocess."""

from __future__ import annotations

import sys

import pytest

from rn_forge.kiln.modules.core import process


def test_standard_output_can_go_to_standard_error(
    capfd: pytest.CaptureFixture[str],
) -> None:
    process.run(
        "print",
        sys.executable,
        "-c",
        "print('x')",
        capture_output=False,
        stdout_to_stderr=True,
    )

    captured = capfd.readouterr()
    assert captured.out == ""
    assert captured.err.strip() == "x"
