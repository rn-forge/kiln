"""The `[docs] port` config key."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.lang.models import ModelValidationError

from rn_forge.kiln.composition.manager import load as load_config
from tests.conftest import write_config


def test_the_docs_port_defaults_to_8080(tmp_path: Path) -> None:
    root = write_config(tmp_path, name="demo")
    assert load_config(root).docs.port == 8080


@pytest.mark.parametrize("port", [0, 65536])
def test_a_docs_port_out_of_range_is_refused(tmp_path: Path, port: int) -> None:
    root = write_config(tmp_path, name="demo", docs_extra=f"port = {port}")
    with pytest.raises(ModelValidationError) as raised:
        load_config(root)
    assert "docs.port" in raised.value.message
    assert "Extra inputs" not in raised.value.message
