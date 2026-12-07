"""The commands kiln's CLI exposes, one module each."""

from __future__ import annotations

from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.commands.configure import configure
from rn_forge.kiln.commands.diff import diff
from rn_forge.kiln.commands.doctor import doctor
from rn_forge.kiln.commands.generate import (
    docs_generate,
    generate_app,
    generate_package,
)
from rn_forge.kiln.commands.info import prompt
from rn_forge.kiln.commands.new import new
from rn_forge.kiln.commands.upgrade import upgrade

__all__ = [
    "apply",
    "configure",
    "diff",
    "docs_generate",
    "doctor",
    "generate_app",
    "generate_package",
    "new",
    "prompt",
    "upgrade",
]
