"""Every documented `kiln new` command resolves through kiln's option parsing."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest
import typer
from rn_forge.commons.exceptions import AppException
from rn_forge.kiln.commands.new import resolve_config
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.main import app

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.docs
README = ROOT / "README.md"
CREATING = ROOT / "docs/runbooks/creating-a-repo.md"
PAGES = (
    README,
    ROOT / "docs/guides/using-kiln.md",
    *sorted((ROOT / "docs/runbooks").glob("*.md")),
)
FENCE = re.compile(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", re.MULTILINE | re.DOTALL)
OPTIONS = (
    "archetype",
    "backend",
    "frontend",
    "module",
    "config",
    "owner",
    "allow_untested",
)


def _candidates(text: str) -> list[str]:
    lines = [
        line
        for block in FENCE.findall(text)
        for line in re.sub(r"\\\n", " ", block).splitlines()
    ]
    spans = re.findall(r"`([^`]+)`", FENCE.sub("", text))
    return lines + [" ".join(span.split()) for span in spans]


def _new_commands(page: Path) -> list[list[str]]:
    """The arguments after `kiln new`, for each such command on *page*."""
    found: list[list[str]] = []
    for candidate in _candidates(page.read_text(encoding="utf-8")):
        if "kiln new" not in candidate:
            continue
        tokens = shlex.split(candidate, comments=True)
        for index in range(len(tokens) - 1):
            if tokens[index : index + 2] == ["kiln", "new"]:
                if args := tokens[index + 2 :]:
                    found.append(args)
                break
    return found


def _filled(args: list[str], tmp_path: Path) -> list[str]:
    config = tmp_path / "config.toml"
    config.write_text('[repository]\nowner = "acme"\n', encoding="utf-8")
    values = {
        "<dir>": "demo",
        "<archetype>": ArchetypeName.PYTHON_APP,
        "<owner>": "acme",
        "<file>": str(config),
    }
    return [values.get(arg, arg) for arg in args]


def _resolve(args: list[str]) -> None:
    group = typer.main.get_command(app)
    command = group.get_command(typer.Context(group), "new")
    assert command is not None
    params = command.make_context("new", list(args)).params
    resolve_config(
        params["directory"].name,
        **{key: params[key] for key in OPTIONS},
    )


@pytest.mark.parametrize(
    "args",
    [
        pytest.param(args, id=f"{page.name}-{number}")
        for page in PAGES
        for number, args in enumerate(_new_commands(page))
    ],
)
def test_documented_new_command_resolves(args: list[str], tmp_path: Path) -> None:
    _resolve(_filled(args, tmp_path))


def test_documented_new_commands_are_found() -> None:
    assert _new_commands(README)
    assert _new_commands(CREATING)


def test_new_command_without_an_owner_is_refused() -> None:
    args = ["../x", "--archetype", ArchetypeName.PYTHON_APP, "--yes"]

    with pytest.raises(AppException) as raised:
        _resolve(args)

    assert raised.value.message.startswith("new.owner-required")


def test_readme_shows_how_to_get_kiln() -> None:
    text = README.read_text(encoding="utf-8")

    assert 'uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@' in text
    assert "kiln self install" in text


def test_creation_pages_make_no_retired_claim() -> None:
    for page in (README, CREATING):
        text = page.read_text(encoding="utf-8")
        for claim in (
            "pinned dev dependency",
            "does not initialize Git",
            "-ng` archetypes",
            "react",
            "svelte",
        ):
            assert claim not in text, f"{page.name}: {claim}"
