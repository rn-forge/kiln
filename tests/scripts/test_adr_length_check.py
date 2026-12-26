"""An accepted decision record fits on a screen."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
from rn_forge.commons.fs.documents import YamlUtils

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "adr_length_check.py"
ACCEPTED = "accepted (2027-01-01)"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("adr_length_check", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["adr_length_check"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def check() -> ModuleType:
    return _load()


def _record(root: Path, number: str, words: int, status: str = ACCEPTED) -> None:
    head = f"# ADR-{number}\n\n**Status:** {status}\n\n"
    path = root / "docs" / "adr" / f"ADR-{number}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(head + "word " * (words - len(head.split())), encoding="utf-8")


def test_an_accepted_record_over_the_limit_is_reported(
    check: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, "0001", 301)

    assert check.main(tmp_path) == 1
    err = capsys.readouterr().err
    assert "adr.too-long" in err
    assert "docs/adr/ADR-0001.md" in err
    assert "301" in err


def test_an_accepted_record_at_the_limit_passes(
    check: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, "0001", 300)

    assert check.main(tmp_path) == 0
    assert capsys.readouterr().err == ""


def test_a_retired_record_is_not_counted(check: ModuleType, tmp_path: Path) -> None:
    _record(tmp_path, "0001", 400, "deprecated (2027-01-01)")

    assert check.main(tmp_path) == 0


def test_every_record_over_the_limit_is_named(
    check: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, "0002", 301)
    _record(tmp_path, "0001", 302)

    assert check.main(tmp_path) == 1
    err = capsys.readouterr().err
    assert err.index("ADR-0001.md") < err.index("ADR-0002.md")


def test_kilns_own_records_are_within_the_limit(check: ModuleType) -> None:
    assert check.main(ROOT) == 0


def test_root_lint_runs_the_check() -> None:
    root = YamlUtils.load((ROOT / "Taskfile.yml").read_text(encoding="utf-8"))

    assert {"task": "self:lint:adrs"} in root["tasks"]["lint"]["cmds"]
