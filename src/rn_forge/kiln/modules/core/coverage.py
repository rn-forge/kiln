"""When a `test` leg's coverage can stand in for a second coverage run.

Python legs are decided by `reuses_coverage`, `node-lib`'s local path by
`reuses_node_coverage`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rn_forge.kiln.config import KilnConfig

__all__ = ["reuses_coverage", "reuses_node_coverage"]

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


def reuses_node_coverage(config: KilnConfig) -> bool:
    """Whether `node-lib`'s local path uploads coverage and `sonar` reuses it.

    kiln cannot know what an override of `node:test` measures, so overriding it
    turns the reuse off.

    Args:
        config: The repository's kiln configuration.

    Returns:
        True for a node product without a `node:test` override.
    """
    return config.manifest.layout == "node" and not (
        config.tasks.command_overrides.get("node:test")
    )
