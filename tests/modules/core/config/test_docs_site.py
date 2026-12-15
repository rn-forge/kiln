"""A `docs-site` config refuses what a repository with no code cannot take."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.modules.core.config.manager import ConfigManager
from tests.conftest import write_config


def _load(root: Path):
    return ConfigManager().load(root)


def test_a_docs_site_config_with_its_defaults_loads(tmp_path: Path) -> None:
    write_config(tmp_path, "docs-site", docs="mkdocs", sonar=False, release="none")
    config = _load(tmp_path)
    assert config.manifest.layout == "docs"
    assert config.release == "none"


def test_a_docs_site_release_defaults_to_none(tmp_path: Path) -> None:
    write_config(tmp_path, "docs-site", docs="mkdocs", sonar=False)
    assert _load(tmp_path).release == "none"


@pytest.mark.parametrize("profile", ["none", "external"])
def test_a_docs_site_refuses_a_docs_profile_other_than_mkdocs(
    tmp_path: Path, profile: str
) -> None:
    write_config(tmp_path, "docs-site", docs=profile, sonar=False, release="none")
    with pytest.raises(AppException, match=r"docs\.profile"):
        _load(tmp_path)


def test_a_docs_site_refuses_sonar(tmp_path: Path) -> None:
    write_config(tmp_path, "docs-site", docs="mkdocs", sonar=True, release="none")
    with pytest.raises(AppException, match=r"ci\.sonar"):
        _load(tmp_path)


def test_a_docs_site_refuses_a_release_other_than_none(tmp_path: Path) -> None:
    write_config(
        tmp_path, "docs-site", docs="mkdocs", sonar=False, release="tag-exists"
    )
    with pytest.raises(AppException, match=r"ci\.release"):
        _load(tmp_path)


def test_a_fixed_value_is_refused_with_the_manifests_message(
    tmp_path: Path,
) -> None:
    write_config(tmp_path, "docs-site", docs="mkdocs", sonar=True, release="none")
    with pytest.raises(AppException) as error:
        _load(tmp_path)
    assert error.value.message == (
        ".rn-forge/kiln/config.toml: ci.sonar is not allowed — a docs-site takes "
        'only `docs.profile = "mkdocs"` and `ci.sonar = false`'
    )
