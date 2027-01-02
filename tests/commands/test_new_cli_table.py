"""`kiln new` keeps the `[cli]` values of the file it is given."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.commands.staging import STAGING
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.constants import CONFIG_PATH, ArchetypeName

from tests.conftest import new_repo

SINGLE = [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL]
NAME = str(ArchetypeName.PYTHON_TOOL)
PACKAGE = "python_tool"
PRODUCT = f"src/{PACKAGE}/product.py"
PRODUCT_TEST = "tests/test_product.py"


@pytest.fixture(autouse=True)
def _in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


def _file(tmp_path: Path, text: str) -> str:
    path = tmp_path / "start.toml"
    path.write_text(text, encoding="utf-8")
    return str(path)


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _read(root: Path, relative: str) -> str:
    return (root / relative).read_text(encoding="utf-8")


@pytest.mark.parametrize("archetype", SINGLE)
def test_new_keeps_the_program_name_and_help(tmp_path: Path, archetype: str) -> None:
    root = tmp_path / "demo"
    config = _file(tmp_path, '[cli]\nname = "bill"\nhelp = "Bill things."\n')

    new_repo(root, archetype=archetype, config=config, yes=True)

    written = _toml(root / CONFIG_PATH)["cli"]
    assert (written["name"], written["help"]) == ("bill", "Bill things.")
    scripts = _toml(root / "pyproject.toml")["project"]["scripts"]
    assert scripts == {"bill": "demo.main:app"}
    if archetype == ArchetypeName.PYTHON_TOOL:
        declared = _toml(root / "src" / "demo" / "cli.toml")["cli"]
        assert (declared["name"], declared["help"]) == ("bill", "Bill things.")


def test_the_tool_installs_under_its_program_name(
    tmp_path: Path, rendered: Callable[[str], Path]
) -> None:
    named, plain = tmp_path / "named" / NAME, tmp_path / "plain" / NAME
    named.parent.mkdir()
    plain.parent.mkdir()
    config = _file(tmp_path, '[cli]\nname = "bill"\n')

    new_repo(named, archetype=ArchetypeName.PYTHON_TOOL, config=config, yes=True)

    product = _read(named, PRODUCT)
    assert 'name="bill"' in product
    assert '"bill.home"' in product
    assert f'version=version("{NAME}")' in product
    assert f'repo="rn-forge/{NAME}"' in product
    test = _read(named, PRODUCT_TEST)
    assert '"bin/bill"' in test
    assert '"completions/_bill"' in test
    assert 'ToolHome("bill", tmp_path)' in test
    assert '"bill.home"' in test
    assert NAME not in test.replace(PACKAGE, "")

    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(plain.parent)
        new_repo(Path(NAME), archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    snapshot = rendered(ArchetypeName.PYTHON_TOOL)
    for relative in (PRODUCT, PRODUCT_TEST):
        assert _read(plain, relative) == _read(snapshot, relative)


@pytest.mark.parametrize("archetype", SINGLE)
def test_a_key_the_file_leaves_out_gets_the_default(
    tmp_path: Path, archetype: str
) -> None:
    root = tmp_path / "demo"
    config = _file(tmp_path, '[cli]\nhelp = "Bill things."\n')

    new_repo(root, archetype=archetype, config=config, yes=True)

    written = _toml(root / CONFIG_PATH)["cli"]
    assert (written["name"], written["help"]) == ("demo", "Bill things.")
    assert written["distribution"] == "demo"
    scripts = _toml(root / "pyproject.toml")["project"]["scripts"]
    assert scripts == {"demo": "demo.main:app"}


def test_new_refuses_a_command_that_does_not_exist_yet(tmp_path: Path) -> None:
    config = _file(
        tmp_path,
        '[[cli.commands]]\nname = "bye"\ntarget = "demo.commands.bye:bye"\n',
    )

    with pytest.raises(AppException, match="new.config-later: cli.commands"):
        new_repo(
            tmp_path / "demo",
            archetype=ArchetypeName.PYTHON_TOOL,
            config=config,
            yes=True,
        )

    assert not (tmp_path / "demo").exists()
    assert not (tmp_path / STAGING).exists()


@pytest.mark.parametrize("archetype", SINGLE)
def test_new_without_a_file_is_unchanged(
    tmp_path: Path, rendered: Callable[[str], Path], archetype: str
) -> None:
    root = tmp_path / str(archetype)

    new_repo(root, archetype=archetype, yes=True)

    written = load_config(root).document
    snapshot = load_config(rendered(archetype)).document
    assert (written.cli, written.lifecycle) == (snapshot.cli, snapshot.lifecycle)
