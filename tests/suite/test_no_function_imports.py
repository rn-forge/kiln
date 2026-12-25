"""kiln's own modules are imported at module level.

The one exception is a module's `__init__.py` importing from its own package,
which keeps the renderers out of the render-free checks.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src"
KILN = SOURCE / "rn_forge" / "kiln"


def _imported(node: ast.AST) -> list[str]:
    if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
        return [node.module]
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    return []


def _function_level_imports(path: Path) -> set[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        (node.lineno, name)
        for function in ast.walk(tree)
        if isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef)
        for node in ast.walk(function)
        for name in _imported(node)
        if name == "rn_forge.kiln" or name.startswith("rn_forge.kiln.")
    }


def _is_lazy_renderer(path: Path, name: str) -> bool:
    relative = path.relative_to(SOURCE)
    if relative.name != "__init__.py" or relative.parent.parent.name != "modules":
        return False
    package = ".".join(relative.parent.parts)
    return name == package or name.startswith(f"{package}.")


def test_only_the_lazy_renderer_imports_sit_inside_a_function() -> None:
    offenders = [
        f"{path.relative_to(ROOT).as_posix()}:{line}: {name}"
        for path in sorted(KILN.rglob("*.py"))
        for line, name in sorted(_function_level_imports(path))
        if not _is_lazy_renderer(path, name)
    ]
    assert offenders == []
