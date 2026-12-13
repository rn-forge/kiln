"""Shared parsing has one implementation."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import rn_forge.kiln as kiln_package
from packaging.utils import canonicalize_name
from rn_forge.kiln.devops.ci import requirement_name

KILN = Path(kiln_package.__file__).parent
MODULES = KILN / "modules"
COMMANDS = KILN / "commands"


def _python_files(*roots: Path) -> list[Path]:
    return sorted(p for root in roots for p in root.rglob("*.py"))


def _defined_names(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.FunctionDef | ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def test_subprocess_only_in_the_process_helper() -> None:
    helper = MODULES / "core" / "process.py"
    importers: list[str] = []
    executors: list[str] = []
    for path in _python_files(MODULES, COMMANDS):
        text = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import) and any(
                alias.name == "subprocess" for alias in node.names
            ):
                importers.append(str(path))
            elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                importers.append(str(path))
        if "Process.execute(" in text and path != helper:
            executors.append(str(path))
    assert importers == []
    assert executors == []
    assert helper.is_file()


def test_one_step_scanner() -> None:
    from rn_forge.kiln.modules.core.steps import step_commands

    lines = ["- run: task a", "  run: |", "    task b", "    task c", "- name: x"]
    assert step_commands(lines, ("run",)) == [
        (1, "task a"),
        (3, "    task b"),
        (4, "    task c"),
    ]
    for path in (
        MODULES / "tasks" / "checks" / "layout.py",
        MODULES / "cicd" / "checks" / "entrypoint.py",
    ):
        assert not {"_RUN_LINE", "STEP_LINE", "BLOCK_SCALAR", "_BLOCK_SCALAR"} & (
            _defined_names(path)
        )


def test_one_docs_helper_each() -> None:
    from rn_forge.kiln.modules.docs import packages, pages, parsed
    from rn_forge.kiln.modules.docs.work import model
    from rn_forge.kiln.modules.docs.findings import error

    assert callable(error)
    assert callable(parsed.local_links)
    assert callable(pages.content_pages)
    assert callable(pages.nav_pages)
    assert callable(model.feature_sort_key)
    assert callable(packages.project_urls)

    # Copies left under the merge rule, if any, are listed here with a reason.
    allowed: dict[str, set[str]] = {}
    gone = {"_error", "_content_pages", "_is_page", "_nav_names", "_FEATURE_FILE_RE"}
    for path in _python_files(MODULES / "docs"):
        assert not (gone & _defined_names(path) - allowed.get(path.name, set())), path


def test_devops_names_follow_packaging() -> None:
    assert canonicalize_name("Foo_Bar.baz") == "foo-bar-baz"
    assert requirement_name("Foo_Bar[x]>=1; python_version>'3'") == "foo-bar"


def _string_constants(path: Path) -> list[str]:
    return [
        node.value
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]


def test_the_epic_layout_is_spelled_once() -> None:
    layout = MODULES / "docs" / "layout.py"
    spelling = re.compile(r"E\(\\d\+\)|F\(\\d\+\)\\\.|E\*-")
    spelled = [
        path.relative_to(KILN).as_posix()
        for path in _python_files(KILN)
        if path != layout
        and any(spelling.search(text) for text in _string_constants(path))
    ]
    assert spelled == []


def test_link_schemes_and_rebasing_live_in_links() -> None:
    links = MODULES / "docs" / "links.py"
    scheme = "^[A-Za-z][A-Za-z0-9+.-]*:"
    offenders: list[str] = []
    for path in _python_files(MODULES / "docs", KILN / "migrations"):
        if path == links:
            continue
        text = path.read_text(encoding="utf-8")
        calls_relpath = any(
            isinstance(node, ast.Attribute) and node.attr == "relpath"
            for node in ast.walk(ast.parse(text))
        )
        if calls_relpath or any(scheme in c for c in _string_constants(path)):
            offenders.append(path.relative_to(KILN).as_posix())
    assert offenders == []


def test_the_work_package_reexports_nothing() -> None:
    tree = ast.parse((MODULES / "docs" / "work" / "__init__.py").read_text("utf-8"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom)]
