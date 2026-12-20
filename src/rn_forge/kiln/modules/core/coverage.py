"""When a Python `test` leg's coverage can stand in for a second coverage run."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rn_forge.kiln.config import KilnConfig

__all__ = ["reuses_coverage"]

_TEST_KEYS = ("python:test", "python:test:coverage")


def reuses_coverage(config: KilnConfig) -> bool:
    """Whether each `test` leg measures coverage and `sonar` combines it.

    kiln cannot know what a command override measures, so an override of
    either test task turns the reuse off. Only a Python product has it.

    Args:
        config: The repository's kiln configuration.

    Returns:
        True for a Python product with neither test task overridden.
    """
    overrides = config.tasks.command_overrides
    return config.manifest.python_product and not any(
        overrides.get(key) for key in _TEST_KEYS
    )
