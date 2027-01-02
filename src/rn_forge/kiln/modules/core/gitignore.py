"""Seeding `.gitignore` with upstream scaffolders' ignore bodies.

Each body is appended once, at scaffold time, before `apply` adds kiln's block.
Rules are never sorted or deduplicated: a negation means something only after
the rule it negates.
"""

from __future__ import annotations

import tempfile
from functools import cache
from pathlib import Path

from rn_forge.kiln.modules.core.process import run

__all__ = ["GITIGNORE", "append", "normalize", "uv_gitignore"]

GITIGNORE = ".gitignore"


def normalize(body: str) -> str:
    """*body* with LF endings, no leading or trailing blank lines and a final newline.

    Returns `""` for a blank body.
    """
    lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n" if lines else ""


def append(root: Path, body: str, tool: str) -> None:
    """Append *body* to `root/.gitignore` under a `## {tool} ##` header.

    The header and body form one section, one blank line after what is there.
    Creates the file if absent; a blank *body* adds nothing, header included.
    """
    target = root / GITIGNORE
    existing = normalize(target.read_text(encoding="utf-8")) if target.is_file() else ""
    normalized = normalize(body)
    section = f"## {tool} ##\n{normalized}" if normalized else ""
    sections = [part for part in (existing, section) if part]
    if sections:
        target.write_text("\n".join(sections), encoding="utf-8")


@cache
def uv_gitignore() -> str:
    """The `.gitignore` body uv writes into a new Git repository.

    Captured in a temporary directory, once per process: the target itself
    never gets a `.git/`.

    Raises:
        AppException: `uv` is not on `PATH`, or exits non-zero.
    """
    with tempfile.TemporaryDirectory(prefix="kiln-uv-") as scratch:
        run(
            "uv-init[gitignore]",
            "uv",
            "init",
            "--name",
            "capture",
            "--vcs",
            "git",
            "--no-readme",
            "--bare",
            cwd=Path(scratch),
        )
        return (Path(scratch) / GITIGNORE).read_text(encoding="utf-8")
