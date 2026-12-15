"""kiln's command line: what it declares, and what it no longer has."""

from __future__ import annotations

import importlib.util
import re
import shutil
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest
from rn_forge.kiln import commands
from rn_forge.kiln.modules.python import scaffold as python_scaffold
from rn_forge.kiln.constants import ArchetypeName

ROOT = Path(__file__).resolve().parents[2]


def _table(path: Path, key: str) -> dict[str, object]:
    return tomllib.loads(path.read_text(encoding="utf-8"))[key]


def test_the_cli_has_no_docs_command() -> None:
    names = [
        command["name"]
        for command in _table(ROOT / ".rn-forge" / "kiln" / "config.toml", "cli")[
            "commands"
        ]
    ]
    assert [name for name in names if name.startswith("docs-")] == []


@pytest.mark.parametrize(
    "path",
    [
        ROOT / "src" / "rn_forge" / "kiln" / "cli.toml",
        ROOT / ".rn-forge" / "kiln" / "config.toml",
    ],
)
def test_init_is_not_a_command(path: Path) -> None:
    names = [command["name"] for command in _table(path, "cli")["commands"]]
    assert "init" not in names
    assert not hasattr(commands, "init")
    assert "init" not in commands.__all__


_GONE_FROM_COMMANDS = (
    "_final_steps",
    "_run_task",
    "_missing_seeds",
    "_seed_rows",
    "_seed",
    "_ALWAYS_REPLACED",
    "_EPICS_INDEX",
    "_EPIC_ROW",
    "_has_content",
    "_replaced_seeds",
    "_dedupe_gitignore",
    "_surviving_group",
    "_require_packages",
    "_require_clean",
    "_git_remote_name",
    "_origin_owner",
    "_init_name",
    "_init_preflight",
    "_INIT_FILES",
    "_own_name",
    "_canonical",
    "_project_name",
    "_archive",
)


def test_adoption_helpers_are_gone() -> None:
    assert [name for name in _GONE_FROM_COMMANDS if hasattr(commands, name)] == []
    assert importlib.util.find_spec("rn_forge.kiln.modules.core.remote") is None
    assert not hasattr(python_scaffold, "add_task_tools")
    assert not hasattr(python_scaffold, "missing_task_tools")


def test_no_source_mentions_init() -> None:
    source = ROOT / "src" / "rn_forge" / "kiln"
    hits = [
        str(path.relative_to(ROOT))
        for pattern in ("*.py", "*.j2", "*.toml")
        for path in source.rglob(pattern)
        if "kiln init" in path.read_text(encoding="utf-8")
    ]
    assert hits == []


def test_no_source_names_the_adopt_prompt() -> None:
    pattern = re.compile(r"kiln prompt (--name )?adopt|prompts/adopt")
    source = ROOT / "src" / "rn_forge" / "kiln"
    hits = [
        str(path.relative_to(ROOT))
        for path in source.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and pattern.search(path.read_text(encoding="utf-8", errors="ignore"))
    ]
    assert hits == []


def test_the_default_log_level_is_info() -> None:
    from rn_forge.cli import CliSurface
    from rn_forge.cli.options import LogLevel
    from rn_forge.commons.fs.documents import DocumentUtils

    surface = CliSurface.load(
        DocumentUtils.read(ROOT / "src" / "rn_forge" / "kiln" / "cli.toml"),
        key="cli",
    )

    assert surface.default_log_level is LogLevel.INFO


def test_apply_prints_no_verbose_lines(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    rendered: Callable[[str], Path],
    capfd: pytest.CaptureFixture[str],
) -> None:
    from rn_forge.kiln import main

    root = tmp_path / "repo"
    shutil.copytree(
        rendered(ArchetypeName.PYTHON_TOOL),
        root,
        ignore=shutil.ignore_patterns(".venv", ".uv-cache", ".git", "__pycache__"),
    )
    monkeypatch.chdir(root)

    code = main.app(["apply", "--dry-run"])

    captured = capfd.readouterr()
    output = captured.out + captured.err
    assert code == 0
    assert "read_file" not in output


def test_repo_upgrade_is_hidden(capsys: pytest.CaptureFixture[str]) -> None:
    from rn_forge.kiln.main import app

    app(["--help"])
    out = capsys.readouterr().out
    assert "upgrade" in out
    assert "repo-upgrade" not in out


@pytest.mark.parametrize("name", ["pin", "config-update", "config-upgrade"])
def test_removed_commands_are_gone(name: str) -> None:
    from rn_forge.kiln.main import app

    assert app([name, "--help"]) == 2
    names = [
        command["name"]
        for command in _table(ROOT / "src" / "rn_forge" / "kiln" / "cli.toml", "cli")[
            "commands"
        ]
    ]
    assert name not in names


def test_version_is_gone() -> None:
    from rn_forge.kiln.main import app

    assert app(["version"]) == 2
    names = [
        command["name"]
        for command in _table(ROOT / "src" / "rn_forge" / "kiln" / "cli.toml", "cli")[
            "commands"
        ]
    ]
    assert "version" not in names


def test_generate_docs_writes_the_derived_pages(
    tmp_path: Path,
    rendered: Callable[[str], Path],
) -> None:
    from rn_forge.kiln.main import app

    root = tmp_path / "repo"
    shutil.copytree(
        rendered(ArchetypeName.PYTHON_TOOL),
        root,
        ignore=shutil.ignore_patterns(".venv", ".uv-cache", ".git", "__pycache__"),
    )
    mkdocs = root / "mkdocs.yml"
    fresh = mkdocs.read_text(encoding="utf-8")
    stale = re.sub(
        r"(# BEGIN derived nav\n).*?(\s*# END derived nav)",
        r"\1  - Stale: stale.md\2",
        fresh,
        flags=re.DOTALL,
    )
    assert stale != fresh
    mkdocs.write_text(stale, encoding="utf-8")

    assert app(["generate", "docs", str(root)]) == 0
    assert mkdocs.read_text(encoding="utf-8") == fresh
    assert app(["docs-generate", str(root)]) == 2


def test_root_commands_are_the_shape() -> None:
    import typer
    from rn_forge.kiln.main import app

    group = typer.main.get_command(app)
    context = typer.Context(group)
    visible = {
        name
        for name in group.list_commands(context)
        if not group.get_command(context, name).hidden
    }
    assert visible == {
        "new",
        "apply",
        "diff",
        "doctor",
        "upgrade",
        "configure",
        "generate",
        "prompt",
        "self",
    }


def test_no_command_has_its_own_json_switch() -> None:
    from rn_forge.kiln.commands import output

    assert not hasattr(output, "use_json")
    sources = (ROOT / "src" / "rn_forge" / "kiln" / "commands").rglob("*.py")
    assert [p.name for p in sources if "use_json" in p.read_text("utf-8")] == []
