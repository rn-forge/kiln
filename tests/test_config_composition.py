"""`KilnConfig` composes what one module needs from another."""

from __future__ import annotations

from rn_forge.kiln.config import members

import configparser
from pathlib import Path

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.cicd import registry
from tests.conftest import write_config
from rn_forge.kiln.constants import ArchetypeName

REPO = Path(__file__).resolve().parents[1]
COMPOSITION = [
    "rn_forge.kiln.config -> rn_forge.kiln.modules.**",
    "rn_forge.kiln.modules.registry -> rn_forge.kiln.modules.**",
]


def test_the_independence_contract_ignores_only_composition() -> None:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(REPO / ".importlinter", encoding="utf-8")
    section = parser["importlinter:contract:concern-modules-are-independent"]
    ignored = [
        line.strip() for line in section["ignore_imports"].splitlines() if line.strip()
    ]
    assert ignored == COMPOSITION


def test_config_composes_the_ci_facts(tmp_path: Path) -> None:
    config = KilnConfig.load(write_config(tmp_path, ArchetypeName.PYTHON_LIB))
    assert config.ci_checks == registry.enabled_names(
        config.ci, config.archetype, len(members(config))
    )
    assert config.ci_matrix() == registry.render_matrix(ArchetypeName.PYTHON_LIB)
    assert config.ci_matrix(every_archetype=True) == registry.render_matrix(None)
