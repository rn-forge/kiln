"""Tests for `kiln-devops publishable`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rn_forge.kiln.devops import cli


def _project(
    root: Path,
    rel: str,
    name: str,
    version: str,
    *,
    tags: list[str] | None = None,
    deps: list[str] | None = None,
) -> None:
    folder = root / rel
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "project.json").write_text(
        json.dumps({"name": name, "tags": ["publishable"] if tags is None else tags}),
        encoding="utf-8",
    )
    (folder / "package.json").write_text(
        json.dumps(
            {
                "name": f"@x/{name}",
                "version": version,
                "dependencies": {d: "^1.0.0" for d in deps or []},
            }
        ),
        encoding="utf-8",
    )


@pytest.fixture
def tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _project(tmp_path, "libs/a", "a", "1.0.0", deps=["@x/b"])
    _project(tmp_path, "libs/b", "b", "1.0.0")
    _project(tmp_path, "libs/c", "c", "9.9.9", tags=["internal"])
    _project(tmp_path, "node_modules/dep", "dep", "2.0.0")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_lists_publishable_projects_with_versions(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["publishable"]) == 0
    assert capsys.readouterr().out == "a 1.0.0\nb 1.0.0\n"


def test_dirs_lists_project_directories(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["publishable", "--dirs"]) == 0
    assert capsys.readouterr().out == "a libs/a\nb libs/b\n"


def test_dirs_names_a_root_project_dot(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _project(tmp_path, ".", "root", "1.0.0")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["publishable", "--dirs"]) == 0
    assert capsys.readouterr().out == "root .\n"


def test_one_version_prints_the_shared_version(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["publishable", "--one-version"]) == 0
    assert capsys.readouterr().out == "1.0.0\n"


def test_one_version_refuses_differing_versions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _project(tmp_path, "libs/a", "a", "1.0.0")
    _project(tmp_path, "libs/b", "b", "2.0.0")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["publishable", "--one-version"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "::error::kiln-devops: Expected one version across the publishable projects,"
        " found: 1.0.0, 2.0.0\n"
    )


def test_one_version_refuses_when_there_are_no_projects(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    assert cli.main(["publishable", "--one-version"]) == 1
    assert capsys.readouterr().err == (
        "::error::kiln-devops: Expected one version across the publishable projects, found: none\n"
    )


def test_ordered_puts_dependencies_first(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["publishable", "--ordered"]) == 0
    assert capsys.readouterr().out == "b 1.0.0 libs/b @x/b\na 1.0.0 libs/a @x/a\n"


def test_ordered_refuses_a_cycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _project(tmp_path, "libs/a", "a", "1.0.0", deps=["@x/b"])
    _project(tmp_path, "libs/b", "b", "1.0.0", deps=["@x/a"])
    monkeypatch.chdir(tmp_path)
    assert cli.main(["publishable", "--ordered"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        captured.err
        == "::error::kiln-devops: dependency cycle among publishable projects\n"
    )


def test_a_missing_package_json_exits_2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _project(tmp_path, "libs/a", "a", "1.0.0")
    (tmp_path / "libs/a/package.json").unlink()
    monkeypatch.chdir(tmp_path)
    assert cli.main(["publishable"]) == 2
    assert capsys.readouterr().err.startswith("kiln-devops: ")
