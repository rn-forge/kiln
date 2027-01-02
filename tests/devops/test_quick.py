"""Tests for the filter that leaves out the tests marked `slow`."""

from __future__ import annotations

from pathlib import Path

import pytest

from rn_forge.kiln.devops import cli, quick

TABLE = "[tool.pytest.ini_options]\n"


def _write(root: Path, text: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    return root


@pytest.mark.parametrize(
    ("manifest", "arguments", "expected"),
    [
        ("", [], "not slow"),
        (TABLE + 'addopts = "-ra"\n', [], "not slow"),
        (
            TABLE + "addopts = \"-ra -m 'not scaffold'\"\n",
            [],
            "(not scaffold) and not slow",
        ),
        (
            TABLE + 'addopts = ["-ra", "-m", "not scaffold"]\n',
            [],
            "(not scaffold) and not slow",
        ),
        (
            '[tool.pytest]\naddopts = ["-m", "not scaffold"]\n',
            [],
            "(not scaffold) and not slow",
        ),
        (
            TABLE + "addopts = \"-m 'not scaffold'\"\n",
            ["-m", "docs"],
            "(docs) and not slow",
        ),
        (TABLE + 'addopts = "-mdocs"\n', [], "(docs) and not slow"),
    ],
)
def test_the_filter_keeps_the_marker_expression_in_force(
    tmp_path: Path, manifest: str, arguments: list[str], expected: str
) -> None:
    root = _write(tmp_path, manifest)
    assert quick.marker_filter(root, arguments) == expected


def test_the_filter_reads_the_nearest_pytest_table(tmp_path: Path) -> None:
    _write(tmp_path, TABLE + "addopts = \"-m 'not scaffold'\"\n")
    member = _write(tmp_path / "packages" / "alpha", '[project]\nname = "alpha"\n')
    assert quick.marker_filter(member) == "(not scaffold) and not slow"


def test_quick_filter_prints_the_expression(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(tmp_path / "api", TABLE + 'addopts = "-m docs"\n')
    monkeypatch.chdir(tmp_path)
    assert cli.main(["quick-filter", "api"]) == 0
    assert capsys.readouterr().out == "(docs) and not slow\n"


@pytest.mark.parametrize(
    ("manifest", "argv"),
    [("not toml [", []), ("", [".."])],
    ids=["not-toml", "outside"],
)
def test_quick_filter_refuses_bad_input(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    manifest: str,
    argv: list[str],
) -> None:
    monkeypatch.chdir(_write(tmp_path / "repo", manifest))
    assert cli.main(["quick-filter", *argv]) == 2
