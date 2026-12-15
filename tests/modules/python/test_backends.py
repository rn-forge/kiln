"""The backends table has a row for every backend the settings accept."""

from __future__ import annotations

from typing import get_args

from rn_forge.kiln.modules.python.backends import BACKENDS
from rn_forge.kiln.modules.python.config import ApiPart


def test_every_backend_value_has_a_row() -> None:
    assert set(BACKENDS) == set(get_args(ApiPart.model_fields["backend"].annotation))


def test_fastapi_and_django_rows() -> None:
    fastapi, django = BACKENDS["fastapi"], BACKENDS["django"]
    assert fastapi.client
    assert fastapi.starter
    assert fastapi.framework_edge
    assert not fastapi.manage_py
    assert not django.client
    assert not django.starter
    assert not django.framework_edge
    assert django.manage_py
