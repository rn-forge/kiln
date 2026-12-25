"""`resolve_release` reads the modes an archetype's manifest lists."""

from __future__ import annotations

import pytest

from rn_forge.kiln.modules.cicd.config import CiConfig, resolve_release
from rn_forge.kiln.constants import ArchetypeName


@pytest.mark.parametrize(
    ("archetype", "expected"),
    [
        (ArchetypeName.PYTHON_APP, "tag-exists"),
        (ArchetypeName.PYTHON_LIB, "tag-exists"),
        (ArchetypeName.PYTHON_WEB_APP, "tag-exists"),
        (ArchetypeName.NODE_LIB, "nx-dispatch"),
        (ArchetypeName.DOCS_SITE, "none"),
    ],
)
def test_release_defaults_to_the_manifests_first_mode(
    archetype: str, expected: str
) -> None:
    assert resolve_release(CiConfig(), archetype) == expected


@pytest.mark.parametrize(
    ("archetype", "mode"),
    [
        (ArchetypeName.PYTHON_APP, "pypi"),
        (ArchetypeName.PYTHON_WEB_API, "npm"),
        (ArchetypeName.NODE_LIB, "tag-exists"),
        (ArchetypeName.DOCS_SITE, "tag-exists"),
        (ArchetypeName.PYTHON_LIB, "nx-dispatch"),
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
