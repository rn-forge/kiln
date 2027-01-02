"""Shape tests for `kiln-devops`: a pure core, one dispatch table, one page reader."""

from __future__ import annotations

import argparse
import ast
import re
from pathlib import Path

from rn_forge.kiln.devops import cli, umbrella
from rn_forge.kiln.modules.docs.work import model

CI = Path(cli.__file__).with_name("ci.py")

ARGV = {
    "plan": [],
    "releasable": ["ok"],
    "released": [],
    "smoke": ["pkg"],
    "integration": ["pkg"],
    "verify-release": ["--source", "pypi"],
    "adapters": [],
    "sonar-target": [],
    "sonar-local": [],
    "release-state": ["v1"],
    "release-source": ["v1"],
    "release-publish": ["v1", "--title", "T", "--target", "abc1234", "a.whl"],
    "docs-only": [],
    "notes": ["CHANGELOG.md", "1.0.0"],
    "changelog": ["CHANGELOG.md", "0.2.0"],
    "bump": ["CHANGELOG.md", "patch"],
    "publishable": [],
    "dist-resolve": ["dist"],
    "dist-verify": ["dist"],
    "site-assemble": [],
    "consumer": ["root"],
    "licenses": ["--format", "pnpm"],
    "requirements": [],
    "umbrella": ["--sha", "abc1234"],
    "upgrade-package": ["pkg"],
    "tested": ["key"],
    "quick-filter": [],
    "evidence": ["collect", "--run", "1", "--sha", "abc1234", "--controls", "c.json"],
}


def test_ci_is_pure() -> None:
    text = CI.read_text(encoding="utf-8")
    assert "import subprocess" not in text
    assert "print(" not in text


def test_every_evidence_step_dispatches_by_func() -> None:
    parser = cli._parser()
    steps = {
        "collect": ["--run", "1", "--sha", "abc1234", "--controls", "c.json"],
        "render": ["--run", "1", "--release", "1"],
    }
    for step, argv in steps.items():
        assert callable(parser.parse_args(["evidence", step, *argv]).func), step


def test_every_subcommand_dispatches_by_func() -> None:
    parser = cli._parser()
    action = next(
        a
        for a in parser._actions
        if isinstance(a, argparse._SubParsersAction)  # pyright: ignore[reportPrivateUsage]
    )
    assert set(action.choices) == set(ARGV)
    for name, argv in ARGV.items():
        assert callable(parser.parse_args([name, *argv]).func), name


PAGES = {
    1: "# Release 1 — First\n\n|  |  |\n| -- | -- |\n| **Status** | shipped |\n"
    "| **Date** | 2026-01-01 |\n\nBody one.\n\n## Criteria\n\n- a\n",
    2: "# Release 2 — Second\n\n|  |  |\n| -- | -- |\n| **Status** | shipped |\n\nBody two.\n",
    3: "# Release 3 — Third\n\n|  |  |\n| -- | -- |\n| **Status** | draft |\n\nBody three.\n",
}


def test_umbrella_and_work_read_pages_alike(tmp_path: Path) -> None:
    for number, text in PAGES.items():
        page = tmp_path / "releases" / "R1-R10" / f"release-{number}" / "index.md"
        page.parent.mkdir(parents=True)
        page.write_text(text, encoding="utf-8")
    shipped = {r.tag: r for r in umbrella.shipped(tmp_path / "releases")}
    pages = {r.name: r.page for r in model.load_work(tmp_path).releases}
    assert set(pages) == {"release-1", "release-2", "release-3"}
    assert {t for t, p in pages.items() if p.get("Status") == "shipped"} == set(shipped)
    for tag, release in shipped.items():
        page = pages[tag]
        lines = page.path.read_text(encoding="utf-8").splitlines()
        end = model.metadata_end(lines)
        assert end is not None
        assert release.title == page.title
        assert release.notes == "\n".join(lines[end:]).strip("\n") + "\n"


DEVOPS = Path(cli.__file__).parent
STARTERS = {"run", "Popen", "call", "check_call", "check_output"}


def test_only_proc_starts_a_process() -> None:
    found: list[str] = []
    for path in sorted(DEVOPS.glob("*.py")):
        if path.name == "proc.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Attribute)
                and node.attr in STARTERS
                and isinstance(node.value, ast.Name)
                and node.value.id == "subprocess"
            ):
                found.append(f"{path.name}:{node.lineno}")
            if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                found.extend(
                    f"{path.name}:{node.lineno}"
                    for a in node.names
                    if a.name in STARTERS
                )
    assert found == []


def test_dependency_fields_are_spelled_once() -> None:
    found = [
        path.name
        for path in sorted(DEVOPS.glob("*.py"))
        if path.name != "package_json.py"
        and any(
            isinstance(node, ast.Constant) and node.value == "peerDependencies"
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        )
    ]
    assert found == []


PARSERS = re.compile(r"json\.loads|tomllib\.loads")


def test_devops_parses_json_and_toml_in_one_place_each() -> None:
    found = {
        path.name: count
        for path in sorted(DEVOPS.glob("*.py"))
        if (count := len(PARSERS.findall(path.read_text(encoding="utf-8"))))
    }
    assert found == {"nx.py": 1, "package_json.py": 1, "uv.py": 1}


def test_devops_never_calls_sys_exit() -> None:
    found = [
        f"{path.name}:{node.lineno}"
        for path in sorted(DEVOPS.glob("*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Attribute)
        and node.attr == "exit"
        and isinstance(node.value, ast.Name)
        and node.value.id == "sys"
    ]
    assert found == []
