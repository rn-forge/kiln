"""kiln's own tasks, in `tasks/self.yml`, say what they run."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_golden_validate_says_that_it_runs_setup() -> None:
    tasks = yaml.safe_load((ROOT / "tasks" / "self.yml").read_text(encoding="utf-8"))

    desc = tasks["tasks"]["golden:validate"]["desc"]
    assert "task setup" in desc
    assert "uv sync" not in desc
