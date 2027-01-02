"""`kiln prompt`: shipped one-time procedures."""

from __future__ import annotations

import json
import re
import subprocess
import zipfile
from pathlib import Path

import pytest

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln.commands.info import prompt

ROOT = Path(__file__).resolve().parents[2]
PROMPTS = ["port-docs", "rewrite-docs"]
SNAPSHOTS = ROOT / "tests/fixtures/snapshots"


@pytest.fixture(autouse=True)
def plain_console():
    yield
    console.set_mode(OutputMode.PLAIN)


@pytest.mark.parametrize("name", PROMPTS)
def test_lists_each_prompt_with_its_summary(
    name: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    prompt(json=True)
    prompts = json.loads(capsys.readouterr().out)["prompts"]
    row = next(p for p in prompts if p["name"] == name)
    assert row["summary"]


def test_plain_list_names_each_prompt(
    capsys: pytest.CaptureFixture[str],
) -> None:
    prompt()
    listed = [line.split(":")[0] for line in capsys.readouterr().out.splitlines()]
    assert set(PROMPTS) <= set(listed)


@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("port-docs", "Carrying specs and decisions"),
        ("rewrite-docs", "Rewriting a repository's own docs"),
    ],
)
def test_prints_a_prompt_from_any_directory(
    name: str,
    title: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    prompt(name)
    assert title in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_unknown_prompt_names_it() -> None:
    with pytest.raises(AppException, match="nope"):
        prompt("nope")


def test_the_wheel_contains_the_prompts(tmp_path: Path) -> None:
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(tmp_path)],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    wheel = next(tmp_path.glob("*.whl"))
    shipped = zipfile.ZipFile(wheel).namelist()
    for name in PROMPTS:
        assert f"rn_forge/kiln/prompts/{name}.md" in shipped


@pytest.mark.docs
def test_the_runbook_is_gone_and_unlinked() -> None:
    assert not (ROOT / "docs/runbooks/carrying-specs-and-decisions.md").exists()
    for page in (ROOT / "docs").rglob("*.md"):
        assert "](carrying-specs-and-decisions" not in page.read_text(encoding="utf-8")
    assert "carrying-specs-and-decisions" not in (ROOT / "mkdocs.yml").read_text(
        encoding="utf-8"
    )


def test_no_prompt_names_itself_positionally() -> None:
    for prompt_file in (ROOT / "src/rn_forge/kiln/prompts").glob("*.md"):
        text = prompt_file.read_text(encoding="utf-8")
        assert not re.search(r"kiln prompt [a-z]", text), prompt_file.name


def test_adopt_is_not_a_prompt(
    capsys: pytest.CaptureFixture[str],
) -> None:
    prompt(json=True)
    names = [p["name"] for p in json.loads(capsys.readouterr().out)["prompts"]]
    assert names == PROMPTS
    with pytest.raises(
        AppException,
        match="no prompt named adopt; available: port-docs, rewrite-docs",
    ):
        prompt("adopt")


def test_the_prompt_file_is_gone() -> None:
    prompts = ROOT / "src/rn_forge/kiln/prompts"
    assert not (prompts / "adopt.md").exists()
    assert sorted(p.name for p in prompts.glob("*.md")) == [
        f"{name}.md" for name in PROMPTS
    ]


def test_rewrite_docs_starts_only_where_the_voice_is_rendered() -> None:
    """The check that stops the procedure on an old kiln must pass on this one."""
    text = (ROOT / "src/rn_forge/kiln/prompts/rewrite-docs.md").read_text(
        encoding="utf-8"
    )
    found = re.search(r"^grep -n '\^(.+)' docs/_structure\.md$", text, re.MULTILINE)
    assert found, "rewrite-docs.md lost the grep that detects a kiln too old"
    cells = list(SNAPSHOTS.iterdir())
    assert cells
    for cell in cells:
        page = (cell / "docs/_structure.md").read_text(encoding="utf-8")
        assert found.group(1) in page.splitlines(), cell.name


def test_rewrite_docs_names_markers_and_a_task_that_exist() -> None:
    text = (ROOT / "src/rn_forge/kiln/prompts/rewrite-docs.md").read_text(
        encoding="utf-8"
    )
    index = (SNAPSHOTS / "python-tool/docs/adr/index.md").read_text(encoding="utf-8")
    for marker in ("BEGIN rn-forge kiln", "END rn-forge kiln"):
        assert marker in text
        assert marker in index
    assert "task self:docs:facts -- --repo" in text
    assert "  docs:facts:" in (ROOT / "tasks/self.yml").read_text(encoding="utf-8")
