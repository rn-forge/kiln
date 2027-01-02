"""The modules this kiln ships."""

from __future__ import annotations

from functools import cache

from rn_forge.kiln.modules.base import ModuleRegistry
from rn_forge.kiln.modules.cicd import CICD
from rn_forge.kiln.modules.core import CORE
from rn_forge.kiln.modules.docs import DOCS
from rn_forge.kiln.modules.instructions import InstructionsModule
from rn_forge.kiln.modules.node import NODE
from rn_forge.kiln.modules.python import PYTHON
from rn_forge.kiln.modules.tasks import TASKS

__all__ = ["builtin"]


@cache
def builtin() -> ModuleRegistry:
    """A registry of every module this kiln ships."""
    instructions = InstructionsModule(TASKS.public_tasks)
    return ModuleRegistry([CORE, PYTHON, NODE, DOCS, TASKS, CICD, instructions])
