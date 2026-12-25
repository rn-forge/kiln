"""Tests for `kiln-devops bump`."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from rn_forge.kiln.devops import cli, proc

CHANGELOG = "# Changelog\n\n## [Unreleased]\n\n- Added a thing.\n"


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[list[str]]:
    monkeypatch.chdir(tmp_path)
    recorded: list[list[str]] = []

    def fake(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        recorded.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="1.2.3\n", stderr="")

    monkeypatch.setattr(proc.subprocess, "run", fake)
    return recorded


def test_bump_rejects_an_unknown_bump(
    calls: list[list[str]], capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["bump", "CHANGELOG.md", "huge"]) == 2
    assert capsys.readouterr().err == "kiln-devops: pass patch, minor, major or x.y.z\n"
    assert calls == []


@pytest.mark.parametrize(
    ("package", "tail"), [(None, []), ("web", ["--package", "web"])]
)
def test_bump_passes_a_keyword_with_bump_flag(
    calls: list[list[str]], package: str | None, tail: list[str]
) -> None:
    extra = ["--package", package] if package else []
    assert cli.main(["bump", "CHANGELOG.md", "minor", *extra]) == 0
    assert calls == [
        ["uv", "version", "--bump", "minor", *tail],
        ["uv", "version", "--short", *tail],
    ]


@pytest.mark.parametrize(
    ("package", "tail"), [(None, []), ("web", ["--package", "web"])]
)
def test_bump_passes_a_version_verbatim(
    calls: list[list[str]], package: str | None, tail: list[str]
) -> None:
    extra = ["--package", package] if package else []
    assert cli.main(["bump", "CHANGELOG.md", "2.0.0", *extra]) == 0
    assert calls == [
        ["uv", "version", "2.0.0", *tail],
        ["uv", "version", "--short", *tail],
    ]


def test_bump_requires_an_unreleased_section_when_the_changelog_exists(
    calls: list[list[str]], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
    assert cli.main(["bump", "CHANGELOG.md", "patch"]) == 1
    assert capsys.readouterr().err == (
        "kiln-devops: no heading for version Unreleased in the changelog\n"
    )
    assert calls == []


def test_bump_stamps_the_changelog_with_the_new_version(
    calls: list[list[str]], tmp_path: Path
) -> None:
    path = tmp_path / "CHANGELOG.md"
    path.write_text(CHANGELOG, encoding="utf-8")
    assert cli.main(["bump", "CHANGELOG.md", "patch"]) == 0
    text = path.read_text(encoding="utf-8")
    assert "## [1.2.3] - " in text
    assert text.index("## [Unreleased]") < text.index("## [1.2.3]")


def test_bump_returns_1_when_uv_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)

    def fail(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(2, argv)

    monkeypatch.setattr(proc.subprocess, "run", fail)
    assert cli.main(["bump", "CHANGELOG.md", "patch"]) == 1
