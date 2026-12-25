"""Plan and apply moves of ngkit tarballs and their peer floors."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rn_forge.kiln.modules.node import ranges
from rn_forge.kiln.modules.node.angular import NGKIT_RANGE
from rn_forge.kiln.utils import ranges as utils_ranges

OLD_NG = (
    "https://github.com/rn-forge/ngkit/releases/download/v0.4.0/rn-forge-ng-0.4.0.tgz"
)
OLD_TW = (
    "https://github.com/rn-forge/ngkit/releases/download/v0.4.0/"
    "rn-forge-ng-tailwind-0.4.0.tgz"
)


def _package(root: Path, dependencies: dict[str, str], **sections: object) -> Path:
    path = root / "package.json"
    path.write_text(
        json.dumps({"name": "@demo/source", "dependencies": dependencies, **sections}),
        encoding="utf-8",
    )
    return path


def _read(root: Path) -> dict[str, object]:
    return json.loads((root / "package.json").read_text(encoding="utf-8"))


def test_an_old_ngkit_tarball_moves_to_kiln_release(tmp_path: Path) -> None:
    _package(tmp_path, {"@rn-forge/ng": OLD_NG})

    (move,) = ranges.plan(tmp_path)

    assert move == ranges.Move(
        "package.json", "@rn-forge/ng", OLD_NG, "^0.9.0", "0.4.0", True
    )


def test_a_current_tarball_moves_to_npm(tmp_path: Path) -> None:
    current = (
        "https://github.com/rn-forge/ngkit/releases/download/v0.9.0/"
        "rn-forge-ng-0.9.0.tgz"
    )
    _package(tmp_path, {"@rn-forge/ng": current})

    (move,) = ranges.plan(tmp_path)

    assert move.new == "^0.9.0"
    assert move.old_floor == "0.9.0"
    assert move.breaking is False


def test_an_older_npm_range_moves_to_kiln_release(tmp_path: Path) -> None:
    _package(tmp_path, {"@rn-forge/ng": "^0.7.0"})

    (move,) = ranges.plan(tmp_path)

    assert move == ranges.Move(
        "package.json", "@rn-forge/ng", "^0.7.0", "^0.9.0", "0.7.0", True
    )


def test_a_current_range_and_a_workspace_link_are_left_alone(tmp_path: Path) -> None:
    _package(
        tmp_path,
        {
            "@angular/cdk": "~22.0.4",
            "@angular/localize": "^22.0.6",
            "@rn-forge/ng": NGKIT_RANGE,
            "@rn-forge/ng-bootstrap": "workspace:^",
        },
    )

    assert ranges.plan(tmp_path) == []


def test_no_package_json_plans_nothing(tmp_path: Path) -> None:
    assert ranges.plan(tmp_path) == []


def test_tailwind_adds_missing_peers_and_raises_low_ones(tmp_path: Path) -> None:
    _package(tmp_path, {"@angular/cdk": "~22.2.0", "@rn-forge/ng-tailwind": OLD_TW})

    moves = ranges.plan(tmp_path)

    assert [(m.name, m.old, m.new) for m in moves] == [
        ("@rn-forge/ng-tailwind", OLD_TW, NGKIT_RANGE),
        ("@angular/aria", None, "^22.2.6"),
        ("@angular/cdk", "~22.2.0", "~22.2.6"),
    ]


def test_a_peer_at_or_above_its_floor_is_left_alone(tmp_path: Path) -> None:
    _package(
        tmp_path,
        {
            "@angular/aria": "~22.2.7",
            "@angular/cdk": "^23.0.0",
            "@rn-forge/ng-tailwind": NGKIT_RANGE,
        },
    )

    assert ranges.plan(tmp_path) == []


def test_bootstrap_adds_missing_peers_and_raises_low_ones(tmp_path: Path) -> None:
    _package(
        tmp_path,
        {"@angular/cdk": "~22.0.0", "@rn-forge/ng-bootstrap": NGKIT_RANGE},
    )

    moves = ranges.plan(tmp_path)

    assert [(m.name, m.old, m.new) for m in moves] == [
        ("@angular/cdk", "~22.0.0", "~22.0.4"),
        ("@angular/localize", None, "^22.0.6"),
    ]


def test_bootstrap_peers_at_or_above_their_floors_are_left_alone(
    tmp_path: Path,
) -> None:
    _package(
        tmp_path,
        {
            "@angular/cdk": "~22.2.0",
            "@angular/localize": "^22.0.6",
            "@rn-forge/ng-bootstrap": NGKIT_RANGE,
        },
    )

    assert ranges.plan(tmp_path) == []


def test_write_replaces_in_place_and_adds_peers_sorted(tmp_path: Path) -> None:
    _package(
        tmp_path,
        {"@rn-forge/ng": OLD_NG, "@rn-forge/ng-tailwind": OLD_TW},
        devDependencies={"nx": "24.0.4"},
    )

    ranges.write(tmp_path, ranges.plan(tmp_path))

    package = _read(tmp_path)
    assert package["dependencies"] == {
        "@angular/aria": "^22.2.6",
        "@angular/cdk": "^22.2.6",
        "@rn-forge/ng": NGKIT_RANGE,
        "@rn-forge/ng-tailwind": NGKIT_RANGE,
    }
    assert list(package["dependencies"]) == sorted(package["dependencies"])
    assert package["devDependencies"] == {"nx": "24.0.4"}


def test_release_notes_are_the_sections_crossed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    changelog = (
        "## 0.7.0 (2026-12-07)\n\nseven\n\n## 0.6.0 (2026-11-20)\n\nsix\n\n"
        "## 0.5.0 (2026-11-18)\n\nfive\n\n## 0.4.0 (2026-11-15)\n\nfour\n"
    )
    monkeypatch.setattr(utils_ranges, "_fetch", lambda _: changelog)
    _package(tmp_path, {"@rn-forge/ng": OLD_NG})

    notes = ranges.release_notes(ranges.plan(tmp_path))

    assert "seven" in notes and "six" in notes and "five" in notes
    assert "four" not in notes


def test_unreachable_release_notes_give_the_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(utils_ranges, "_fetch", lambda _: None)
    _package(tmp_path, {"@rn-forge/ng": OLD_NG})

    notes = ranges.release_notes(ranges.plan(tmp_path))

    assert notes.endswith("/rn-forge/ngkit/v0.9.0/CHANGELOG.md")
