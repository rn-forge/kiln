"""`[ci.checks]` is validated from the registry."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.cicd.config import CiConfig
from rn_forge.kiln.modules.cicd.policies import LicensePolicy
from tests.modules.cicd.support import _root
from rn_forge.kiln.composition.manager import load as load_config


def _load(checks: dict[str, Any]) -> CiConfig:
    return CiConfig(checks=checks)


def test_bool_switches() -> None:
    assert _load({"secret-scan": False}).checks == {"secret-scan": False}
    assert _load({"licenses": True}).checks == {"licenses": True}


def test_unknown_name() -> None:
    with pytest.raises(
        ValidationError, match="ci.checks.nope is not a configurable check"
    ):
        _load({"nope": True})


@pytest.mark.parametrize(
    ("name", "kind"), [("internal-ranges", "derived"), ("pnpm-audit", "standard")]
)
def test_switchless_check(name: str, kind: str) -> None:
    with pytest.raises(
        ValidationError, match=f"ci.checks.{name} is {kind} and has no switch"
    ):
        _load({name: True})


def test_policy_table() -> None:
    ci = _load({"licenses": {"deny": ["GPL-*"], "ignore": ["x"]}})
    assert ci.licenses_policy() == LicensePolicy(deny=["GPL-*"], ignore=["x"])
    default = CiConfig().licenses_policy()
    assert default.deny == ["GPL", "GPL-*", "AGPL", "AGPL-*", "UNKNOWN"]
    assert default.ignore == []


def test_table_for_a_check_without_policy() -> None:
    with pytest.raises(ValidationError, match="ci.checks.scorecard takes no policy"):
        _load({"scorecard": {"x": 1}})


def test_unknown_policy_key() -> None:
    with pytest.raises(ValidationError):
        _load({"licenses": {"allow": []}})


@pytest.mark.parametrize("value", [False, True])
def test_table_only(value: bool) -> None:
    with pytest.raises(
        ValidationError,
        match="ci.checks.pip-audit is always on; set a table with ignore",
    ):
        _load({"pip-audit": value})


def test_doctor_full_defaults_to_every_run(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_TOOL)

    assert load_config(root).ci.doctor_full == "every-run"
