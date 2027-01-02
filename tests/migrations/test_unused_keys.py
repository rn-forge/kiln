"""Tests for rn_forge.kiln.migrations.unused_keys."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from tests.conftest import write_config

from rn_forge.commons.exceptions import AppException
from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH
from rn_forge.kiln.composition.manager import load as load_config

DEFAULTS = [
    (ArchetypeName.PYTHON_APP, "ci.provider", '\n[ci]\nprovider = "github"\n'),
    (ArchetypeName.PYTHON_APP, "ci.hooks.docs", "\n[ci.hooks]\ndocs = []\n"),
    (
        ArchetypeName.PYTHON_WEB_API,
        "archetype.admin_ui",
        "\n[archetype]\nadmin_ui = false\n",
    ),
]
SET = [
    (ArchetypeName.PYTHON_APP, "ci.provider", '\n[ci]\nprovider = "ado"\n'),
    (
        ArchetypeName.PYTHON_APP,
        "ci.hooks.docs",
        '\n[ci.hooks]\ndocs = ["./.github/actions/x"]\n',
    ),
    (
        ArchetypeName.PYTHON_APP,
        "ci.sonar_organization",
        '\n[ci]\nsonar_organization = "acme"\n',
    ),
    (
        ArchetypeName.PYTHON_APP,
        "ci.sonar_organization",
        '\n[ci]\nsonar_organization = ""\n',
    ),
    (
        ArchetypeName.PYTHON_WEB_API,
        "archetype.admin_ui",
        "\n[archetype]\nadmin_ui = true\n",
    ),
]


def _present(document: Any, path: str) -> bool:
    for part in path.split("."):
        if not isinstance(document, dict) or part not in document:
            return False
        document = document[part]
    return True


@pytest.mark.parametrize(("archetype", "key", "tail"), DEFAULTS)
def test_a_retired_key_at_its_default_is_dropped(
    tmp_path: Path, archetype: str, key: str, tail: str
) -> None:
    root = write_config(tmp_path, archetype, tail=tail)

    config = load_config(root)

    assert not _present(config.document.model_dump(), key)


@pytest.mark.parametrize(("archetype", "key", "tail"), SET)
def test_a_retired_key_set_otherwise_is_refused(
    tmp_path: Path, archetype: str, key: str, tail: str
) -> None:
    root = write_config(tmp_path, archetype, tail=tail)

    with pytest.raises(AppException, match=key.replace(".", r"\.")):
        load_config(root)


def test_apply_writes_a_config_without_the_retired_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write_config(
        tmp_path,
        ArchetypeName.PYTHON_TOOL,
        name="demo",
        tail='\n[ci]\nprovider = "github"\n',
    )
    monkeypatch.chdir(root)

    apply(force_all=True)

    assert "provider" not in (root / CONFIG_PATH).read_text(encoding="utf-8")


def test_a_mkdocs_profile_is_dropped(tmp_path: Path) -> None:
    root = write_config(tmp_path, docs_extra='profile = "mkdocs"')

    config = load_config(root)

    assert "profile" not in type(config.document.docs).model_fields


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ('profile = "none"', "docs.profile"),
        ('profile = "external"', "docs.profile"),
        ('external_url = "https://x"', "docs.external_url"),
    ],
)
def test_another_profile_is_refused(tmp_path: Path, line: str, key: str) -> None:
    root = write_config(tmp_path, docs_extra=line)

    with pytest.raises(AppException, match=key.replace(".", r"\.")):
        load_config(root)
