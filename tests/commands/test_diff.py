"""`kiln diff`: inspection.

Built over the same rendered-repo fixture as `test_apply.py` — already scaffolded and passing, so no `uv init` is
needed.
"""

from __future__ import annotations

import inspect
import json
import subprocess
from collections.abc import Callable
import shutil
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import snapshot

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.commands.diff import diff
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.constants import STATE_PATH, ArchetypeName
from rn_forge.kiln.modules.core.checks.generated import block_body, digest


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    cycle.apply(root)
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def _last_json(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    out = capsys.readouterr().out.strip().splitlines()
    return json.loads(out[-1])


def _edit_taskfile(repo: Path) -> None:
    target = repo / "Taskfile.yml"
    target.write_text(
        target.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )


def test_clean_repo_diff_prints_nothing_and_exits_0(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diff()
    assert capsys.readouterr().out == ""


def test_edited_artifact_diff_names_the_path_and_raises(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _edit_taskfile(repo)
    with pytest.raises(AppException):
        diff()
    out = capsys.readouterr().out
    assert "Taskfile.yml" in out
    assert "# edit" in out


def test_diff_limits_to_the_named_paths(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _edit_taskfile(repo)
    editorconfig = repo / ".editorconfig"
    editorconfig.write_text(
        editorconfig.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )
    gitignore = repo / ".gitignore"
    gitignore.write_text(
        gitignore.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )

    with pytest.raises(AppException, match="differ"):
        diff([Path("Taskfile.yml"), Path(".editorconfig")], json=True)
    paths = [row["path"] for row in _last_json(capsys)["diffs"]]
    assert sorted(paths) == [".editorconfig", "Taskfile.yml"]


def test_an_unknown_path_is_refused_by_name(repo: Path) -> None:
    with pytest.raises(AppException, match=r"diff\.unknown-path.*nope\.txt"):
        diff([Path("nope.txt")])
    key = next(c.key for c in cycle.prepare(repo).plan.changes if c.key != c.path)
    with pytest.raises(AppException, match="diff.unknown-path"):
        diff([Path(key)])


def _turn_sonar_off(repo: Path) -> None:
    config = repo / ".rn-forge" / "kiln" / "config.toml"
    text = config.read_text(encoding="utf-8")
    assert "# sonar = true" in text
    config.write_text(text.replace("# sonar = true", "sonar = false"), encoding="utf-8")


def _record(repo: Path, key: str, **entry: str) -> None:
    state_path = repo / STATE_PATH
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["entries"][key] = entry
    state_path.write_text(json.dumps(state), encoding="utf-8")


def _diff_rows(
    capsys: pytest.CaptureFixture[str], paths: list[Path] | None = None
) -> dict[str, str]:
    with pytest.raises(AppException, match="differ"):
        diff(paths, json=True)
    return {row["path"]: row["diff"] for row in _last_json(capsys)["diffs"]}


def test_a_file_an_apply_would_delete_is_shown_as_deleted(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    content = (repo / "tasks" / "sonar.yml").read_text(encoding="utf-8")
    _turn_sonar_off(repo)

    text = _diff_rows(capsys)["tasks/sonar.yml"]

    lines = text.splitlines()
    assert lines[:2] == ["--- tasks/sonar.yml", "+++ /dev/null"]
    assert lines[3:] == [f"-{line}" for line in content.splitlines()]


def test_an_edited_file_an_apply_would_delete_shows_the_edit(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = repo / "tasks" / "sonar.yml"
    target.write_text(target.read_text(encoding="utf-8") + "# mine\n", encoding="utf-8")
    _turn_sonar_off(repo)

    text = _diff_rows(capsys)["tasks/sonar.yml"]

    assert "+++ /dev/null" in text
    assert "-# mine" in text.splitlines()


@pytest.mark.parametrize("edit", [False, True], ids=["clean", "edited"])
def test_a_block_an_apply_would_remove_is_shown_as_removed(
    repo: Path, capsys: pytest.CaptureFixture[str], edit: bool
) -> None:
    begin, end = "# BEGIN mine", "# END mine"
    text = f"above\n{begin}\nfirst\nsecond\n{end}\nbelow\n"
    body = block_body(text, begin)
    assert body is not None
    _record(
        repo,
        "notes.txt#mine",
        path="notes.txt",
        kind="block",
        content_hash=digest(body),
        begin_marker=begin,
        end_marker=end,
    )
    if edit:
        text = text.replace("second", "changed")
    (repo / "notes.txt").write_text(text, encoding="utf-8")

    lines = _diff_rows(capsys)["notes.txt"].splitlines()

    assert lines[:2] == ["--- notes.txt", "+++ notes.txt"]
    assert lines[3:] == ["-first", "-changed" if edit else "-second"]


def test_a_deletion_alone_makes_diff_fail(repo: Path) -> None:
    (repo / "old.txt").write_text("kiln's\n", encoding="utf-8")
    _record(
        repo, "old.txt", path="old.txt", kind="managed", content_hash=digest("kiln's\n")
    )

    with pytest.raises(AppException, match=r"1 artifact\(s\) differ from disk"):
        diff()


def test_diff_takes_the_path_of_a_file_an_apply_would_delete(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _turn_sonar_off(repo)

    rows = _diff_rows(capsys, [Path("tasks/sonar.yml")])

    assert list(rows) == ["tasks/sonar.yml"]


def test_a_forgotten_file_is_not_shown(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(repo, "gone.txt", path="gone.txt", kind="managed", content_hash="0")

    diff(json=True)

    assert _last_json(capsys)["diffs"] == []


def test_diff_agrees_with_what_an_apply_deletes(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _turn_sonar_off(repo)
    shown = {
        path for path, text in _diff_rows(capsys).items() if "+++ /dev/null" in text
    }
    before = {path for path in repo.rglob("*") if path.is_file()}

    cycle.apply(repo)

    deleted = {
        path.relative_to(repo).as_posix() for path in before if not path.exists()
    }
    assert shown
    assert shown == deleted


@pytest.fixture
def reference(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_LIB, "reference")
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


@pytest.fixture
def old(tmp_path: Path, reference: Path) -> Path:
    root = tmp_path / "old"
    (root / "docs").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    (root / "Taskfile.yml").write_text("version: '3'\n", encoding="utf-8")
    (root / ".gitignore").write_text("own\n", encoding="utf-8")
    (root / "docs" / "index.md").write_text("own\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("own\n", encoding="utf-8")
    shutil.copyfile(reference / "README.md", root / "README.md")
    (root / "legacy.yml").write_text("x: 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


def test_every_class_is_reported_once(
    reference: Path, old: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diff(old=str(old), json=True)
    rows = _last_json(capsys)["inventory"]
    got = {(r["path"], r["kind"], r["status"]) for r in rows}
    assert len(rows) == len({r["path"] for r in rows})
    assert {
        ("Taskfile.yml", "managed", "differs"),
        (".gitignore", "block", "differs"),
        ("docs/index.md", "seeded", "differs"),
        ("pyproject.toml", "scaffolded", "differs"),
        ("README.md", "scaffolded", "same"),
        ("legacy.yml", "old-only", "old-only"),
        (".editorconfig", "managed", "reference-only"),
    } <= got


def test_old_only_rows_come_last_in_plain_output(
    reference: Path, old: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diff(old=str(old))
    lines = capsys.readouterr().out.strip().splitlines()
    body, summary = lines[:-1], lines[-1]
    assert body[-1].split()[-1] == "legacy.yml"
    order = ("managed", "block", "seeded", "scaffolded", "old-only")
    kinds = [order.index(line.split()[0]) for line in body]
    assert kinds == sorted(kinds)
    for kind in order:
        assert kind in summary
    assert summary.endswith("1 old-only")


def test_diff_writes_nothing(reference: Path, old: Path) -> None:
    before = snapshot(reference, old)
    diff(old=str(old))
    assert snapshot(reference, old) == before


def test_exits_zero_with_differences(reference: Path, old: Path) -> None:
    diff(old=str(old))


def test_config_and_state_are_not_rows(
    reference: Path, old: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diff(old=str(old), json=True)
    rows = _last_json(capsys)["inventory"]
    assert rows
    assert not [r for r in rows if r["path"].startswith(".rn-forge/kiln/")]


def test_a_directory_that_is_not_a_git_repository_is_refused(
    reference: Path, tmp_path: Path
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(AppException, match="inventory.not-a-git-repo"):
        diff(old=str(plain))


def test_old_with_paths_is_refused(reference: Path, old: Path) -> None:
    with pytest.raises(AppException, match="inventory.paths-with-old"):
        diff([Path("README.md")], old=str(old))


def test_old_is_an_option() -> None:
    assert list(inspect.signature(diff).parameters) == [
        "paths",
        "old",
        "json",
    ]
    assert "--old" in (diff.__doc__ or "")


def test_diff_shows_a_python_version_an_apply_would_raise(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = repo / ".python-version"
    path.write_text("3.13\n", encoding="utf-8")

    lines = _diff_rows(capsys)[".python-version"].splitlines()

    assert lines[:2] == ["--- .python-version", "+++ .python-version"]
    assert lines[3:] == ["-3.13", "+3.14"]
    assert path.read_bytes() == b"3.13\n"


def test_diff_takes_python_version_as_a_path(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = repo / ".python-version"
    path.write_text("3.14\n", encoding="utf-8")
    _edit_taskfile(repo)

    diff([Path(".python-version")])
    assert capsys.readouterr().out == ""

    path.write_text("3.13\n", encoding="utf-8")
    rows = _diff_rows(capsys, [Path(".python-version")])
    assert list(rows) == [".python-version"]


def test_diff_shows_a_missing_python_version_as_new(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / ".python-version").unlink(missing_ok=True)

    lines = _diff_rows(capsys)[".python-version"].splitlines()

    assert lines[:2] == ["--- /dev/null", "+++ .python-version"]
    assert lines[3:] == ["+3.14"]
