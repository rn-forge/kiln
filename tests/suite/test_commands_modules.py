"""One module per command."""

from __future__ import annotations

import ast
import importlib
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KILN = ROOT / "src" / "rn_forge" / "kiln"
PACKAGE = "rn_forge.kiln.commands"
SETS_THE_PIN = {"new", "upgrade"}


def test_every_cli_target_resolves_to_a_command_module() -> None:
    document = tomllib.loads((KILN / "cli.toml").read_text(encoding="utf-8"))
    targets = [command["target"] for command in document["cli"]["commands"]]
    assert targets
    for target in targets:
        module_name, _, name = target.partition(":")
        assert module_name.startswith(f"{PACKAGE}.")
        assert module_name != PACKAGE
        assert hasattr(importlib.import_module(module_name), name)


def _command_imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names if a.name.startswith(f"{PACKAGE}."))
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == PACKAGE:
                found.update(f"{PACKAGE}.{a.name}" for a in node.names)
            elif node.module.startswith(f"{PACKAGE}."):
                found.add(node.module)
    return found


def test_command_modules_import_no_other_command_module() -> None:
    for path in sorted((KILN / "commands").glob("*.py")):
        if path.name == "__init__.py":
            continue
        allowed = {f"{PACKAGE}.output", f"{PACKAGE}.finalize"}
        if path.name == "new.py":
            allowed |= {
                f"{PACKAGE}.packages",
                f"{PACKAGE}.ask",
                f"{PACKAGE}.choices",
                f"{PACKAGE}.staging",
            }
        if path.name == "generate.py":
            allowed |= {f"{PACKAGE}.packages"}
        if path.name == "apply.py":
            allowed |= {f"{PACKAGE}.ask", f"{PACKAGE}.reconcile"}
        if path.name == "upgrade.py":
            allowed |= {f"{PACKAGE}.reconcile"}
        if path.name == "configure.py":
            allowed |= {f"{PACKAGE}.ask"}
        assert _command_imports(path) - allowed == set(), path.name


def _calls(tree: ast.Module) -> set[str]:
    """Every call in *tree* written as `name()` or `owner.name()`."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            found.add(func.id)
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            found.add(f"{func.value.id}.{func.attr}")
    return found


def _calls_reconcile(tree: ast.Module) -> bool:
    imported = any(
        isinstance(node, ast.ImportFrom)
        and node.module == f"{PACKAGE}.reconcile"
        and "reconcile" in {a.name for a in node.names}
        for node in ast.walk(tree)
    )
    return imported and "reconcile" in _calls(tree)


def test_every_rendering_command_refuses_another_kiln() -> None:
    document = tomllib.loads((KILN / "cli.toml").read_text(encoding="utf-8"))
    targets = {
        command["target"].partition(":")[0].removeprefix(f"{PACKAGE}.")
        for command in document["cli"]["commands"]
    }
    paths = {path.stem: path for path in (KILN / "commands").glob("*.py")}
    trees = {
        name: ast.parse(path.read_text(encoding="utf-8"))
        for name, path in paths.items()
    }
    rendering = {
        name
        for name, tree in trees.items()
        if _calls(tree) & {"cycle.apply", "cycle.execute"} or _calls_reconcile(tree)
    }
    while True:
        helpers = {f"{PACKAGE}.{name}" for name in rendering - targets}
        importers = {
            name for name, path in paths.items() if _command_imports(path) & helpers
        }
        if importers <= rendering:
            break
        rendering |= importers

    found = rendering & targets
    assert found == {"apply", "configure", "generate", "new", "upgrade"}
    unchecked = [
        f"{name}.py"
        for name in sorted(found - SETS_THE_PIN)
        if "pin.refuse_other_kiln" not in _calls(trees[name])
    ]
    assert unchecked == []


def test_the_old_modules_are_gone_and_none_is_large() -> None:
    assert not (KILN / "commands.py").exists()
    assert not (KILN / "doctor.py").exists()
    for path in sorted((KILN / "commands").glob("*.py")):
        assert len(path.read_text(encoding="utf-8").splitlines()) <= 350, path.name


def test_commands_import_neither_subprocess_nor_state_store() -> None:
    for path in sorted((KILN / "commands").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert "subprocess" not in {a.name for a in node.names}, path.name
            elif isinstance(node, ast.ImportFrom):
                assert "StateStore" not in {a.name for a in node.names}, path.name
