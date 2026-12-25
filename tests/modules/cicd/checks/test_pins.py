"""`ci-pins`: SHA-pinned actions, and a `permissions:` key on every job."""

from __future__ import annotations

import re
from pathlib import Path

from tests.conftest import run_check

from rn_forge.kiln import checks
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.cicd.checks import pins
from rn_forge.kiln.modules.core import cycle
from tests.modules.cicd.support import _root
from rn_forge.kiln.constants import ArchetypeName

PINNED = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1"


def _codes(root: Path) -> list[str]:
    return sorted(f.code for f in run_check(pins.NAME, root))


def test_a_pinned_workflow_with_permissions_passes(repo) -> None:
    body = f"jobs:\n  a:\n    permissions:\n      contents: read\n    steps:\n      - uses: {PINNED}\n      - uses: ./.github/actions/setup\n"
    assert _codes(repo(**{".github__workflows__ci.yml": body})) == []


def test_a_tag_ref_is_unpinned(repo) -> None:
    body = "jobs:\n  a:\n    permissions: {}\n    steps:\n      - uses: actions/checkout@v4 # v4\n"
    assert _codes(repo(**{".github__workflows__ci.yml": body})) == ["ci.unpinned"]


def test_a_job_without_permissions_is_reported(repo) -> None:
    body = f"jobs:\n  a:\n    steps:\n      - uses: {PINNED}\n"
    assert _codes(repo(**{".github__workflows__ci.yml": body})) == ["ci.permissions"]


def test_an_action_is_checked_for_pins(repo) -> None:
    body = "runs:\n  using: composite\n  steps:\n    - uses: astral-sh/setup-uv@main\n"
    assert _codes(repo(**{".github__actions__setup__action.yml": body})) == [
        "ci.unpinned"
    ]


def test_a_yaml_workflow_is_checked_for_pins(repo) -> None:
    body = "jobs:\n  a:\n    permissions: {}\n    steps:\n      - uses: actions/checkout@v4 # v4\n"
    assert _codes(repo(**{".github__workflows__release.yaml": body})) == ["ci.unpinned"]


def test_a_yaml_workflow_is_checked_for_permissions(repo) -> None:
    body = f"jobs:\n  a:\n    steps:\n      - uses: {PINNED}\n"
    assert _codes(repo(**{".github__workflows__release.yaml": body})) == [
        "ci.permissions"
    ]


def test_a_yaml_action_is_checked_for_pins(repo) -> None:
    body = "runs:\n  using: composite\n  steps:\n    - uses: astral-sh/setup-uv@main\n"
    assert _codes(repo(**{".github__actions__setup__action.yaml": body})) == [
        "ci.unpinned"
    ]


def test_yml_and_yaml_are_both_read(repo) -> None:
    body = "jobs:\n  a:\n    permissions: {}\n    steps:\n      - uses: actions/checkout@v4 # v4\n"
    files = {
        ".github__workflows__ci.yml": body,
        ".github__workflows__release.yaml": body,
    }
    assert _codes(repo(**files)) == ["ci.unpinned", "ci.unpinned"]


def test_a_managed_workflow_is_not_scanned(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_APP)
    cycle.apply(root)
    ci = root / ".github/workflows/ci.yml"
    ci.write_text(
        re.sub(r"@[0-9a-f]{40}", "@v4", ci.read_text(encoding="utf-8"), count=1),
        encoding="utf-8",
    )
    assert _codes(root) == []


def test_a_repository_workflow_beside_managed_ones_is_scanned(tmp_path: Path) -> None:
    root = _root(tmp_path, ArchetypeName.PYTHON_APP)
    cycle.apply(root)
    extra = root / ".github/workflows/extra.yml"
    extra.write_text(
        "jobs:\n  a:\n    permissions: {}\n    steps:\n      - uses: actions/checkout@v4 # v4\n",
        encoding="utf-8",
    )
    assert _codes(root) == ["ci.unpinned"]
