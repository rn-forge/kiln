"""The `docs` suite and marker select the tests that read this repository's docs."""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MODULE_MARKED = (
    "tests/test_docs_commands.py",
    "tests/test_docs_reference.py",
    "tests/test_docs_runbooks.py",
    "tests/test_yaml_formatter_choice.py",
)
NAMED = {
    "tests/test_formatting_clean.py": (
        "test_rendered_yaml_is_clean_under_its_own_config",
        "test_the_tools_are_locked",
        "test_this_repositorys_yaml_is_clean",
        "test_the_formatter_runs_on_a_dirty_file",
    ),
    "tests/commands/test_apply.py": (
        "test_the_drift_runbook_s_command_restores_the_file",
    ),
    "tests/commands/test_prompt.py": ("test_the_runbook_is_gone_and_unlinked",),
    "tests/commands/test_untested_archetype.py": (
        "test_the_catalogue_marks_the_archetype_untested",
    ),
    "tests/devops/test_ci.py": ("test_plan_outputs_match_documented_keys",),
    "tests/modules/cicd/test_pages.py": ("test_the_idea_row_is_gone",),
    "tests/modules/docs/test_build_rules.py": (
        "test_kiln_s_own_steps_name_both_gates",
    ),
    "tests/modules/cicd/test_sonar.py": (
        "test_standard_names_both_keys_in_its_ci_example",
    ),
    "tests/scripts/test_golden_matrix.py": (
        "test_the_policy_names_the_parity_check",
        "test_the_policy_names_the_python_check",
    ),
}


def _expected() -> set[str]:
    nodes = {
        f"{rel}::{name}"
        for name, rel in (
            (node.name, rel)
            for rel in MODULE_MARKED
            for node in ast.parse((ROOT / rel).read_text(encoding="utf-8")).body
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        )
    }
    for rel, names in NAMED.items():
        nodes.update(f"{rel}::{name}" for name in names)
    return nodes


def test_pyproject_declares_the_docs_suite_and_marker() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["tool"]["workspace-ci"]["suites"] == {"docs": ["-m", "docs"]}
    markers = data["tool"]["pytest"]["ini_options"]["markers"]
    assert any(m.startswith("docs:") for m in markers)


def test_the_docs_marker_selects_the_doc_reading_tests() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-n",
            "0",
            "-m",
            "docs",
            "tests",
        ],
        env={**os.environ, "KILN_TEST_OFFLINE": "1"},
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    selected = {
        re.sub(r"\[.*\]$", "", line.strip())
        for line in result.stdout.splitlines()
        if "::" in line
    }
    assert selected == _expected()
