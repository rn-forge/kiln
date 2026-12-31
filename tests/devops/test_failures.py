"""Every `kiln-devops` subcommand fails with one exit code and one message form."""

from __future__ import annotations

import argparse
import io
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from rn_forge.kiln.devops import cli

VARIABLES = ("EVENT_NAME", "REF_TYPE", "REF_NAME", "REPOSITORY_URL", "SONAR_TOKEN")


def empty(root: Path) -> None:
    pass


def single(root: Path) -> None:
    (root / "pyproject.toml").write_text(
        '[project]\nname = "data"\nversion = "1.0.0"\n', encoding="utf-8"
    )


def two(root: Path) -> None:
    (root / "pyproject.toml").write_text(
        '[tool.uv.workspace]\nmembers = ["pkgs/*"]\n', encoding="utf-8"
    )
    for name in ("a", "b"):
        member = root / "pkgs" / name
        member.mkdir(parents=True)
        (member / "pyproject.toml").write_text(
            f'[project]\nname = "{name}"\nversion = "1"\n', encoding="utf-8"
        )


def broken(root: Path) -> None:
    (root / "pyproject.toml").write_text("not toml [", encoding="utf-8")


def git(root: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "feature", "."], check=True)


def project(root: Path) -> None:
    member = root / "libs" / "a"
    member.mkdir(parents=True)
    (member / "project.json").write_text(
        '{"name": "a", "tags": ["publishable"]}', encoding="utf-8"
    )


TAG_REF = {"EVENT_NAME": "push", "REF_TYPE": "tag", "REF_NAME": "v1"}
EVIDENCE = ["evidence"]

CASES: dict[str, tuple[Callable[[Path], None], dict[str, str], str, list[str]]] = {
    "plan": (empty, {}, "", ["plan"]),
    "docs-only": (empty, {}, "", ["docs-only", "a", "b"]),
    "releasable": (empty, {}, "", ["releasable", "ok"]),
    "released": (empty, {}, "", ["released"]),
    "smoke": (single, {}, "", ["smoke", "nope"]),
    "smoke-extra": (single, {}, "", ["smoke", "data", "nox"]),
    "smoke-usage": (empty, {}, "", ["smoke"]),
    "integration": (single, {}, "", ["integration", "nope"]),
    "verify-release": (two, {}, "", ["verify-release", "--source", "pypi", "v1"]),
    "adapters": (empty, {}, "", ["adapters"]),
    "sonar-target": (empty, TAG_REF, "", ["sonar-target"]),
    "sonar-target-unset": (empty, {}, "", ["sonar-target"]),
    "sonar-local": (git, {}, "", ["sonar-local", "--branch", "other"]),
    "release-state": (empty, {}, "", ["release-state", "--", "-bad"]),
    "release-source": (empty, {}, "", ["release-source", "--", "-bad"]),
    "release-publish": (
        empty,
        {},
        "",
        ["release-publish", "v1", "--title", "T", "--target", "nope", "a.whl"],
    ),
    "notes": (empty, {}, "", ["notes", "CHANGELOG.md", "1.0.0"]),
    "changelog": (empty, {}, "", ["changelog", "CHANGELOG.md", "0.2.0"]),
    "bump": (empty, {}, "", ["bump", "CHANGELOG.md", "huge"]),
    "publishable": (project, {}, "", ["publishable"]),
    "dist-resolve": (empty, {}, "", ["dist-resolve", "d"]),
    "dist-verify": (empty, {}, "", ["dist-verify", "d"]),
    "site-assemble": (empty, {}, "", ["site-assemble", "a", "b"]),
    "consumer": (empty, {}, "", ["consumer", "l"]),
    "licenses": (empty, {}, "not json", ["licenses", "--format", "pnpm"]),
    "requirements": (empty, {}, "", ["requirements"]),
    "umbrella": (empty, {}, "", ["umbrella", "--sha", "abc1234"]),
    "upgrade-package": (empty, {}, "", ["upgrade-package", "nope"]),
    "tested": (empty, {}, "", ["tested", "store"]),
    "quick-filter": (broken, {}, "", ["quick-filter"]),
    "evidence": (empty, {}, "", EVIDENCE),
    "evidence-collect": (
        empty,
        {},
        "",
        [
            *EVIDENCE,
            "collect",
            "--run",
            "1",
            "--sha",
            "abc1234",
            "--controls",
            "c.json",
        ],
    ),
    "evidence-render": (
        empty,
        {},
        "",
        [*EVIDENCE, "render", "--run", "1", "--release", "1"],
    ),
}


@pytest.mark.parametrize("case", CASES)
def test_bad_input_exits_2(
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    setup, env, stdin, argv = CASES[case]
    monkeypatch.chdir(tmp_path)
    for name in VARIABLES:
        monkeypatch.delenv(name, raising=False)
    setup(tmp_path)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))

    try:
        code: object = cli.main(argv)
    except SystemExit as raised:
        code = raised.code

    assert code == 2
    err = capsys.readouterr().err
    assert any(line.startswith("kiln-devops: ") for line in err.splitlines())


def _choices(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    action = next(
        a
        for a in parser._actions
        if isinstance(a, argparse._SubParsersAction)  # pyright: ignore[reportPrivateUsage]
    )
    return dict(action.choices)


def test_every_subcommand_has_a_case() -> None:
    commands = _choices(cli._parser())
    argvs = [argv for *_, argv in CASES.values()]
    assert set(commands) <= {argv[0] for argv in argvs}
    for step in _choices(commands["evidence"]):
        assert ["evidence", step] in [argv[:2] for argv in argvs], step
