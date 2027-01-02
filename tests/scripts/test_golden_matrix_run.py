"""How `scripts/golden_matrix.py` runs a cell's commands."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "golden_matrix.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("golden_matrix_run", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["golden_matrix_run"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def matrix() -> ModuleType:
    return _load()


def test_a_cell_s_commands_do_not_prune_the_uv_cache(
    matrix: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("KILN_SKIP_PRUNE", raising=False)
    monkeypatch.setenv("KILN_TEST_MARKER", "kept")
    code = (
        "import os, sys; sys.exit(not ("
        "os.environ.get('KILN_SKIP_PRUNE') == '1' "
        "and os.environ.get('KILN_TEST_MARKER') == 'kept'))"
    )

    assert matrix.run([sys.executable, "-c", code], tmp_path)
