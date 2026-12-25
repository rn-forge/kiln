"""Functions and files stay small."""

from __future__ import annotations

import re

import pytest

from tests.conftest import SRC, oversized

PYTHON = SRC / "modules" / "python"

FUNCTION_SCOPES = (
    "modules/instructions",
    "modules/tasks",
    "modules/python",
    "modules/node",
    "modules/docs",
)

FILE_LIMITS = (("modules/docs", 400), ("modules/python/scaffold.py", 300))


def test_no_function_is_large() -> None:
    assert oversized(*FUNCTION_SCOPES) == []


@pytest.mark.parametrize(("scope", "limit"), FILE_LIMITS)
def test_no_module_is_large(scope: str, limit: int) -> None:
    target = SRC / scope
    files = sorted(target.rglob("*.py")) if target.is_dir() else [target]
    large = [
        f"{path.relative_to(SRC).as_posix()} ({lines} lines)"
        for path in files
        if (lines := len(path.read_text(encoding="utf-8").splitlines())) > limit
    ]
    assert large == []


def test_the_python_scaffold_is_split() -> None:
    assert (PYTHON / "uv_init.py").is_file()
    assert (PYTHON / "pyproject.py").is_file()
    assert len((PYTHON / "scaffold.py").read_text("utf-8").splitlines()) <= 300


def test_nav_imports_no_render_helper_from_work() -> None:
    text = (SRC / "modules/docs/nav.py").read_text(encoding="utf-8")
    block = re.search(
        r"from rn_forge\.kiln\.modules\.docs\.work import \(?([^)]*?)(?:\)|\n\n)",
        text,
        re.S,
    )
    imported = block.group(1) if block else ""
    for name in ("title_markup", "epic_range", "range_label"):
        assert name not in imported
