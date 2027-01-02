"""Lifecycle wiring.

`[lifecycle]` in kiln's own declaration (`src/rn_forge/kiln/cli.toml`, held
equal to `.rn-forge/kiln/config.toml` by `tests/commands/test_cli_surface.py`) names
`PRODUCT`; `rn-forge-tooling`'s `build_tool_app` mounts all six verbs under
`kiln self`, so `kiln self doctor` checks the install and `kiln doctor` stays
the repository check.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
import shutil
from importlib import metadata
from pathlib import Path

import pytest

from rn_forge.cli import CliApp, ExitCode
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console
from rn_forge.tooling.cli.lifecycle import build_tool_app

from rn_forge.kiln.commands.doctor import doctor
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.core.config.schema import RootConfig

from tests.conftest import INSTALLED_COMMIT, requires
from rn_forge.kiln.constants import CONFIG_PATH, ArchetypeName

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("RNF_HOME", str(tmp_path / "home"))
    yield
    console.set_mode(OutputMode.PLAIN)


@pytest.fixture
def kiln_cli() -> CliApp:
    """kiln's own declared CLI, built the way an installed kiln's is."""
    return build_tool_app(ROOT / "src" / "rn_forge" / "kiln" / "cli.toml")


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    monkeypatch.chdir(root)
    yield root


@pytest.fixture
def installed(
    kiln_cli: CliApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """An install of this checkout's HEAD from an archive."""
    tarball = tmp_path / "kiln-0.1.0.tar.gz"
    subprocess.run(
        ["git", "archive", "--prefix=kiln-0.1.0/", "-o", str(tarball), "HEAD"],
        cwd=ROOT,
        check=True,
    )
    cache = os.environ.get("UV_CACHE_DIR") or str(ROOT / ".uv-cache")
    monkeypatch.setenv("UV_CACHE_DIR", str(Path(cache).resolve()))
    code = kiln_cli.run(
        ["self", "install", "--archive", str(tarball), "--version", "0.1.0"]
    )
    assert code == 0
    return tmp_path / "home"


_VERBS = ("install", "upgrade", "uninstall", "cleanup", "status", "doctor")


def test_help_lists_self(kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]) -> None:
    assert kiln_cli.run(["--help"]) == 0
    assert "self" in capsys.readouterr().out


def test_self_help_lists_every_verb(
    kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["self", "--help"]) == 0
    out = capsys.readouterr().out
    for verb in _VERBS:
        assert verb in out


def test_bare_verbs_are_not_root_commands(kiln_cli: CliApp) -> None:
    for verb in ("install", "uninstall", "cleanup", "status"):
        assert kiln_cli.run([verb]) == ExitCode.USAGE


def test_self_status_json_has_a_version(
    kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["--json", "self", "status"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"]


def test_self_status_version_matches_the_installed_distribution(
    kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["--json", "self", "status"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"] == metadata.version("rn-forge-kiln")


def test_version_flag_prints_the_distribution_version(
    kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["--version"]) == 0
    assert (
        capsys.readouterr().out.strip() == f"kiln {metadata.version('rn-forge-kiln')}"
    )


def test_self_status_names_the_installed_ref_and_commit(
    kiln_cli: CliApp,
    fake_install: Callable[..., Path],
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_install()
    assert kiln_cli.run(["--json", "self", "status"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ref"] == "feature/v1"
    assert payload["commit"] == INSTALLED_COMMIT


def test_self_status_outside_an_install_is_the_version_alone(
    kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["--json", "self", "status"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"] == metadata.version("rn-forge-kiln")
    assert payload.get("ref") is None
    assert payload.get("commit") is None


def test_self_doctor_checks_the_install(
    kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["self", "doctor"]) == 0
    assert "kiln.home" in capsys.readouterr().out


def test_doctor_checks_the_repository(
    kiln_cli: CliApp, repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["doctor", str(repo)]) == 0
    captured = capsys.readouterr()
    assert "kiln.home" not in captured.out + captured.err


def test_only_is_not_a_doctor_option(kiln_cli: CliApp, repo: Path) -> None:
    assert kiln_cli.run(["doctor", str(repo), "--only", "generated"]) != 0


def test_doctor_help_lists_no_only(
    kiln_cli: CliApp, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kiln_cli.run(["doctor", "--help"]) == 0
    assert "--only" not in capsys.readouterr().out


def test_root_config_carries_the_lifecycle_table() -> None:
    config = RootConfig.model_validate(
        {
            "schema_version": 1,
            "repository": {
                "name": "x",
                "owner": "rn-forge",
                "archetype": ArchetypeName.PYTHON_TOOL,
            },
            "lifecycle": {"product": "a:B", "namespace": "self"},
        }
    )
    assert config.lifecycle == {"product": "a:B", "namespace": "self"}


def test_load_warns_on_a_stale_but_still_valid_schema(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _set_schema_version(repo, 0)

    doctor([repo])

    assert "task kiln:upgrade" in capsys.readouterr().err


def test_load_errors_on_a_stale_schema_that_no_longer_validates(
    repo: Path,
) -> None:
    _set_schema_version(repo, 0)
    _retired_ci_provider(repo)

    with pytest.raises(AppException, match="task kiln:upgrade") as refused:
        doctor([repo])

    assert "ci.provider is no longer a setting" in str(refused.value)


def _set_schema_version(root: Path, version: int) -> None:
    config_path = root / ".rn-forge" / "kiln" / "config.toml"
    text = config_path.read_text(encoding="utf-8")
    assert "schema_version = 1" in text
    config_path.write_text(
        text.replace("schema_version = 1", f"schema_version = {version}"),
        encoding="utf-8",
    )


def _retired_ci_provider(root: Path) -> None:
    config_path = root / ".rn-forge" / "kiln" / "config.toml"
    text = config_path.read_text(encoding="utf-8")
    assert "\n[ci]\n" in text
    config_path.write_text(
        text.replace("\n[ci]\n", '\n[ci]\nprovider = "bogus"\n', 1), encoding="utf-8"
    )


@pytest.mark.network
@requires("uv", "git")
@pytest.mark.slow
def test_self_install_from_an_archive_puts_kiln_on_path(installed: Path) -> None:
    link = installed / "bin" / "kiln"
    assert link.is_symlink()
    assert "kiln/current/" in os.readlink(link)
    result = subprocess.run(
        [str(link), "--json", "self", "status"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "0.1.0" in result.stdout


@pytest.mark.network
@requires("uv", "git")
@pytest.mark.slow
def test_self_doctor_after_an_install_reports_install_ok(
    kiln_cli: CliApp, installed: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert installed.is_dir()
    capsys.readouterr()
    assert kiln_cli.run(["self", "doctor"]) == 0
    out = capsys.readouterr().out
    assert "install.ok" in out
    assert "ERROR" not in out


def test_a_generated_tool_takes_an_install_extension(
    rendered_copy: Callable[..., Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    config = root / CONFIG_PATH
    config.write_text(
        config.read_text(encoding="utf-8")
        + '\n[lifecycle.commands.install]\nextend = "python_tool.extension:install"\n',
        encoding="utf-8",
    )
    (root / "src/python_tool/extension.py").write_text(
        '"""An install extension."""\n\n'
        "from typing import Annotated\n\n"
        "from rn_forge.cli import Option\n\n\n"
        "def install(\n"
        '    source: Annotated[str | None, Option("--source", help="Where the files came from.")] = None,\n'
        ") -> None:\n"
        '    """Install."""\n'
        "    del source\n",
        encoding="utf-8",
    )
    cycle.apply(root)
    for name in [n for n in sys.modules if n.split(".")[0] == "python_tool"]:
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.syspath_prepend(str(root / "src"))
    version = metadata.version
    monkeypatch.setattr(
        metadata,
        "version",
        lambda name: "0.0.0" if name == ArchetypeName.PYTHON_TOOL else version(name),
    )

    app = build_tool_app(root / "src/python_tool/cli.toml")

    assert app.run(["self", "install", "--help"]) == 0
    # Typer colours its help in GitHub Actions, which splits the option's name.
    out = re.sub(r"\x1b\[[0-9;]*m", "", capsys.readouterr().out)
    assert "--source" in out
