"""`kiln new` refuses what it cannot create, and asks before what is untested."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.constants import ArchetypeName
from tests.commands.test_new_asks import _terminal
from tests.conftest import new_repo, requires
from tests.modules.node.test_starter import _config, scaffold

UNSUPPORTED = "new.frontend-unsupported: kiln cannot create an app with the frontend "


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`kiln new` stages beneath the current directory; keep that out of the repo."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _reset_console_mode() -> Any:
    yield
    console.set_mode(OutputMode.PLAIN)


def _file(tmp_path: Path, key: str, value: str, *, nested: bool = False) -> str:
    """A `--config` file that sets `[archetype] key`, in the old nested form if asked."""
    table = f"archetype.{ArchetypeName.PYTHON_WEB_APP}" if nested else "archetype"
    repository = (
        f'[repository]\narchetype = "{ArchetypeName.PYTHON_WEB_APP}"\n\n'
        if nested
        else ""
    )
    path = tmp_path / "given.toml"
    path.write_text(f'{repository}[{table}]\n{key} = "{value}"\n', encoding="utf-8")
    return str(path)


def _given(tmp_path: Path, source: str, key: str, value: str) -> dict[str, str]:
    """The `new` argument that names *value* from *source*."""
    if source == "flag":
        return {key: value}
    return {"config": _file(tmp_path, key, value, nested=source == "nested")}


@pytest.mark.parametrize("mode", ["dry_run", "yes"])
@pytest.mark.parametrize("allow_untested", [False, True])
@pytest.mark.parametrize("source", ["flag", "file", "nested"])
@pytest.mark.parametrize("frontend", ["react", "svelte"])
def test_new_refuses_a_frontend_it_cannot_create(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    frontend: str,
    source: str,
    allow_untested: bool,
    mode: str,
) -> None:
    directory = tmp_path / "demo"
    given = _given(tmp_path, source, "frontend", frontend)

    with pytest.raises(AppException) as raised:
        new_repo(
            directory,
            archetype=ArchetypeName.PYTHON_WEB_APP,
            allow_untested=allow_untested,
            **{mode: True},
            **given,
        )

    name = frontend if source == "flag" else f"{frontend} (from --config)"
    assert raised.value.message == f"{UNSUPPORTED}{name} — it can create: angular"
    assert "allow-untested" not in raised.value.message
    assert capsys.readouterr().out == ""
    assert not directory.exists()
    assert not (tmp_path / ".staging").exists()


@pytest.mark.parametrize("source", ["flag", "file"])
def test_the_refusal_comes_before_any_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    terminal = _terminal(monkeypatch, ["acme", ""], [False])
    given = _given(tmp_path, source, "frontend", "react")

    with pytest.raises(AppException, match="new.frontend-unsupported"):
        new_repo(
            tmp_path / "demo",
            archetype=ArchetypeName.PYTHON_WEB_APP,
            owner=None,
            **given,
        )

    assert terminal.questions == []


def test_the_menu_never_offers_a_frontend_kiln_cannot_create(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminal = _terminal(monkeypatch, [""], [False])

    new_repo(
        tmp_path / "demo",
        archetype=ArchetypeName.PYTHON_WEB_APP,
        allow_untested=True,
    )

    assert [c.value for c in terminal.choices["Frontend"]] == ["angular"]


@pytest.mark.parametrize("source", ["file", "nested"])
def test_an_untested_backend_in_a_file_needs_the_flag(
    tmp_path: Path, source: str
) -> None:
    directory = tmp_path / "demo"
    given = _given(tmp_path, source, "backend", "django")

    with pytest.raises(AppException) as raised:
        new_repo(
            directory,
            archetype=ArchetypeName.PYTHON_WEB_APP,
            dry_run=True,
            **given,
        )

    assert "backend=django from --config" in raised.value.message
    assert "--allow-untested" in raised.value.message
    assert not directory.exists()

    new_repo(
        directory,
        archetype=ArchetypeName.PYTHON_WEB_APP,
        allow_untested=True,
        dry_run=True,
        **given,
    )


@pytest.mark.parametrize(
    ("key", "flag", "in_file"),
    [("backend", "fastapi", "django"), ("frontend", "angular", "react")],
)
def test_a_tested_flag_over_an_untested_file_value_passes(
    tmp_path: Path, key: str, flag: str, in_file: str
) -> None:
    new_repo(
        tmp_path / "demo",
        archetype=ArchetypeName.PYTHON_WEB_APP,
        config=_file(tmp_path, key, in_file),
        dry_run=True,
        **{key: flag},
    )


@pytest.mark.parametrize("source", ["flag", "file"])
def test_an_unknown_frontend_is_left_to_the_validation(
    tmp_path: Path, source: str
) -> None:
    with pytest.raises(AppException, match=r"archetype\.frontend"):
        new_repo(
            tmp_path / "demo",
            archetype=ArchetypeName.PYTHON_WEB_APP,
            dry_run=True,
            **_given(tmp_path, source, "frontend", "vue"),
        )


@requires("uv")
def test_an_existing_repository_with_react_still_loads_and_applies(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    config = _config(root, extra='frontend = "react"')
    scaffold(root, config)

    assert load_config(root).to_document()["archetype"]["frontend"] == "react"
    cycle.apply(root, starters="")


def test_an_existing_repository_with_django_still_loads(tmp_path: Path) -> None:
    root = tmp_path / "root"
    path = root / ".rn-forge" / "kiln" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(
        'schema_version = 1\n\n[repository]\nname = "demo"\nowner = "rn-forge"\n'
        f'archetype = "{ArchetypeName.PYTHON_WEB_APP}"\n\n'
        '[archetype]\nbackend = "django"\n',
        encoding="utf-8",
    )

    assert load_config(root).to_document()["archetype"]["backend"] == "django"
