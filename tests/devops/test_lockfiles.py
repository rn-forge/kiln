"""Tests for `kiln-devops upgrade-package`."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from rn_forge.kiln.devops import cli, proc

UPGRADE_UV = ["uv", "lock", "--upgrade-package"]
UPGRADE_PNPM = [
    "pnpm",
    "update",
    "--recursive",
    "--no-save",
    "--lockfile-only",
    "--depth",
    "Infinity",
]
SYNC = ["task", "sync"]


def _uv_lock(packages: list[tuple[str, str]]) -> str:
    text = 'version = 1\n\n[[package]]\nname = "demo"\nversion = "0.1.0"\n'
    text += 'source = { editable = "." }\n'
    for name, version in packages:
        text += f'\n[[package]]\nname = "{name}"\nversion = "{version}"\n'
        text += 'source = { registry = "https://pypi.org/simple" }\n'
    return text


def _pnpm_lock(packages: list[tuple[str, str]]) -> str:
    text = "lockfileVersion: '9.0'\n\nimporters:\n\n  .: {}\n\npackages:\n\n"
    for name, version in packages:
        key = f"{name}@{version}"
        key = f"'{key}'" if name.startswith("@") else key
        text += f"  {key}:\n    resolution: {{integrity: sha512-x}}\n\n"
    text += "snapshots:\n\n  ignored@9.9.9: {}\n"
    return text


class Fake:
    """Stands in for `proc.run`: records each command and rewrites lock files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.commands: list[list[str]] = []
        self.envs: list[Any] = []
        self.writes: dict[str, str] = {}
        self.failures: dict[str, BaseException] = {}

    def __call__(
        self, command: list[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        self.commands.append(list(command))
        self.envs.append(kwargs.get("env"))
        tool = command[0]
        if tool == "uv" and "uv.lock" in self.writes:
            (self.root / "uv.lock").write_text(self.writes["uv.lock"])
        if tool == "pnpm" and "pnpm-lock.yaml" in self.writes:
            (self.root / "pnpm-lock.yaml").write_text(self.writes["pnpm-lock.yaml"])
        if tool in self.failures:
            raise self.failures[tool]
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Fake:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("KILN_SKIP_PRUNE", raising=False)
    found = Fake(tmp_path)
    monkeypatch.setattr(proc, "run", found)
    return found


def _lock(fake: Fake, name: str, before: str, after: str | None = None) -> None:
    (fake.root / name).write_text(before)
    fake.writes[name] = before if after is None else after


def _bytes(fake: Fake) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in fake.root.iterdir()}


def _failed(code: int = 1) -> subprocess.CalledProcessError:
    return subprocess.CalledProcessError(code, "tool")


def test_an_unlisted_package_moves_in_uv_lock(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    _lock(
        fake,
        "uv.lock",
        _uv_lock([("idna", "3.0"), ("certifi", "1.0"), ("six", "1.0")]),
        _uv_lock([("idna", "3.7"), ("certifi", "2.0"), ("six", "1.0")]),
    )
    assert cli.main(["upgrade-package", "idna"]) == 0
    assert fake.commands == [[*UPGRADE_UV, "idna"], SYNC]
    assert fake.envs[-1]["KILN_SKIP_PRUNE"] == "1"
    assert capsys.readouterr().out == ("uv.lock\nidna 3.0 → 3.7\ncertifi 1.0 → 2.0\n")


def test_an_unlisted_package_moves_in_pnpm_lock(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    _lock(
        fake,
        "pnpm-lock.yaml",
        _pnpm_lock([("@babel/core", "7.0.0"), ("ms", "2.0.0"), ("old", "1.0.0")]),
        _pnpm_lock([("@babel/core", "7.1.0"), ("ms", "2.0.0"), ("new", "1.0.0")]),
    )
    assert cli.main(["upgrade-package", "@babel/core"]) == 0
    assert fake.commands == [[*UPGRADE_PNPM, "@babel/core"], SYNC]
    assert fake.envs[-1]["KILN_SKIP_PRUNE"] == "1"
    assert capsys.readouterr().out == (
        "pnpm-lock.yaml\n@babel/core 7.0.0 → 7.1.0\n"
        "new added → 1.0.0\nold 1.0.0 → removed\n"
    )


def test_each_lock_file_that_holds_the_package_changes(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    _lock(fake, "uv.lock", _uv_lock([("ms", "1.0")]), _uv_lock([("ms", "1.1")]))
    _lock(
        fake,
        "pnpm-lock.yaml",
        _pnpm_lock([("ms", "2.0.0")]),
        _pnpm_lock([("ms", "2.1.0")]),
    )
    assert cli.main(["upgrade-package", "ms"]) == 0
    assert fake.commands == [[*UPGRADE_UV, "ms"], [*UPGRADE_PNPM, "ms"], SYNC]
    assert capsys.readouterr().out == (
        "uv.lock\nms 1.0 → 1.1\npnpm-lock.yaml\nms 2.0.0 → 2.1.0\n"
    )


def test_only_the_lock_file_that_holds_the_package_changes(fake: Fake) -> None:
    _lock(fake, "uv.lock", _uv_lock([("idna", "3.0")]))
    _lock(
        fake,
        "pnpm-lock.yaml",
        _pnpm_lock([("ms", "2.0.0")]),
        _pnpm_lock([("ms", "2.1.0")]),
    )
    assert cli.main(["upgrade-package", "ms"]) == 0
    assert fake.commands == [[*UPGRADE_PNPM, "ms"], SYNC]


def test_every_locked_version_of_a_package_is_listed(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    _lock(
        fake,
        "pnpm-lock.yaml",
        _pnpm_lock([("ms", "1.0.0"), ("ms", "2.0.0")]),
        _pnpm_lock([("ms", "1.0.0"), ("ms", "2.1.3")]),
    )
    assert cli.main(["upgrade-package", "ms"]) == 0
    assert capsys.readouterr().out == (
        "pnpm-lock.yaml\nms 1.0.0, 2.0.0 → 1.0.0, 2.1.3\n"
    )


def test_a_package_that_cannot_move_is_no_failure(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    _lock(fake, "uv.lock", _uv_lock([("idna", "3.0")]))
    assert cli.main(["upgrade-package", "idna"]) == 0
    assert fake.commands == [[*UPGRADE_UV, "idna"]]
    assert capsys.readouterr().out == (
        "idna stays at 3.0: your requirements, or those of the packages that use it,"
        " allow no newer one\n"
    )


@pytest.mark.parametrize("tool", ["uv", "pnpm", "task"])
def test_a_failing_tool_puts_the_lock_files_back(
    fake: Fake, capsys: pytest.CaptureFixture[str], tool: str
) -> None:
    _lock(fake, "uv.lock", _uv_lock([("ms", "1.0")]), _uv_lock([("ms", "1.1")]))
    _lock(
        fake,
        "pnpm-lock.yaml",
        _pnpm_lock([("ms", "2.0.0")]),
        _pnpm_lock([("ms", "2.1.0")]),
    )
    old = _bytes(fake)
    fake.failures[tool] = _failed()
    assert cli.main(["upgrade-package", "ms"]) != 0
    assert _bytes(fake) == old
    error = capsys.readouterr().err
    assert error.startswith("kiln-devops: ")
    assert ("run `task sync`" in error) == (tool == "task")


@pytest.mark.parametrize("tool", ["uv", "task"])
def test_an_interrupt_puts_the_lock_files_back(fake: Fake, tool: str) -> None:
    _lock(fake, "uv.lock", _uv_lock([("ms", "1.0")]), _uv_lock([("ms", "1.1")]))
    old = _bytes(fake)
    fake.failures[tool] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        cli.main(["upgrade-package", "ms"])
    assert _bytes(fake) == old


def _assert_refused(
    fake: Fake, argv: list[str], capsys: pytest.CaptureFixture[str]
) -> str:
    _lock(fake, "uv.lock", _uv_lock([("idna", "3.0")]), _uv_lock([("idna", "3.1")]))
    old = _bytes(fake)
    try:
        code = cli.main(["upgrade-package", *argv])
    except SystemExit as error:
        code = error.code
    assert code != 0
    assert fake.commands == []
    assert _bytes(fake) == old
    return capsys.readouterr().err


def test_an_unknown_package_changes_nothing(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "no lock file holds 'nope'" in _assert_refused(fake, ["nope"], capsys)


def test_no_name_changes_nothing(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "one package" in _assert_refused(fake, [], capsys)


def test_two_names_are_refused(fake: Fake, capsys: pytest.CaptureFixture[str]) -> None:
    assert "one package" in _assert_refused(fake, ["idna", "six"], capsys)


@pytest.mark.parametrize("argv", [["--all"], ["--", "-r"]])
def test_an_option_is_not_a_package_name(
    fake: Fake, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    _assert_refused(fake, argv, capsys)


def test_the_repositorys_own_package_is_not_upgraded(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "no lock file holds 'demo'" in _assert_refused(fake, ["demo"], capsys)


def test_a_name_is_matched_however_it_is_spelled(
    fake: Fake, capsys: pytest.CaptureFixture[str]
) -> None:
    _lock(
        fake,
        "uv.lock",
        _uv_lock([("ruamel-yaml", "0.18")]),
        _uv_lock([("ruamel-yaml", "0.19")]),
    )
    assert cli.main(["upgrade-package", "Ruamel_YAML"]) == 0
    assert "ruamel-yaml 0.18 → 0.19" in capsys.readouterr().out
