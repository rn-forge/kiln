"""`resolve_release` reads the modes an archetype's manifest lists."""

from __future__ import annotations

import pytest

from rn_forge.kiln.modules.cicd.config import CiConfig, resolve_release


@pytest.mark.parametrize(
    ("archetype", "expected"),
    [
        ("python-app", "tag-exists"),
        ("python-lib", "tag-exists"),
        ("python-web-app", "tag-exists"),
        ("node-lib", "nx-dispatch"),
        ("docs-site", "none"),
    ],
)
def test_release_defaults_to_the_manifests_first_mode(
    archetype: str, expected: str
) -> None:
    assert resolve_release(CiConfig(), archetype) == expected


@pytest.mark.parametrize(
    ("archetype", "mode"),
    [
        ("python-app", "pypi"),
        ("python-web-api", "npm"),
        ("node-lib", "tag-exists"),
        ("docs-site", "tag-exists"),
        ("python-lib", "nx-dispatch"),
    ],
)
def test_a_mode_the_manifest_does_not_list_is_refused(
    archetype: str, mode: str
) -> None:
    with pytest.raises(
        ValueError,
        match=rf"ci\.release = '{mode}' is not available for {archetype}; it takes",
    ):
        resolve_release(CiConfig(release=mode), archetype)
