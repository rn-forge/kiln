"""The command modules stand alone: none imports another, the package exports nothing."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMMANDS = ROOT / "src" / "rn_forge" / "kiln" / "commands"
PACKAGE = "rn_forge.kiln.commands"
SHARED = {"reconcile", "packages", "ask", "finalize", "output"}


def _command_modules() -> list[str]:
    document = tomllib.loads(
        (ROOT / ".rn-forge" / "kiln" / "config.toml").read_text(encoding="utf-8")
    )
    targets = [command["target"] for command in document["cli"]["commands"]]
    return sorted({target.partition(":")[0].rsplit(".", 1)[1] for target in targets})


def _imported_modules(name: str, others: set[str]) -> set[str]:
    tree = ast.parse((COMMANDS / f"{name}.py").read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                if alias.name.startswith(f"{PACKAGE}.") and parts[3] in others:
                    found.add(parts[3])
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level == 0 and module.startswith(f"{PACKAGE}."):
                head = module.split(".")[3]
                if head in others:
                    found.add(head)
            if (node.level == 0 and module == PACKAGE) or node.level > 0:
                found.update(alias.name for alias in node.names if alias.name in others)
                if node.level > 0 and module.split(".")[0] in others:
                    found.add(module.split(".")[0])
    return found


def test_no_command_module_imports_another() -> None:
    modules = _command_modules()
    assert modules
    for name in modules:
        others = set(modules) - {name}
        assert _imported_modules(name, others) == set(), name


def test_the_commands_package_defines_and_exports_nothing() -> None:
    tree = ast.parse((COMMANDS / "__init__.py").read_text(encoding="utf-8"))
    assert len(tree.body) == 1
    statement = tree.body[0]
    assert isinstance(statement, ast.Expr)
    assert isinstance(statement.value, ast.Constant)
    assert isinstance(statement.value.value, str)


def test_no_target_names_a_shared_module() -> None:
    assert SHARED.isdisjoint(_command_modules())
