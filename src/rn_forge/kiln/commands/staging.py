"""Where `kiln new` builds a repository before it copies it into place."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.paths import PathUtils

from rn_forge.kiln.utils import printing

__all__ = ["STAGING", "remove", "stage"]

STAGING = ".staging"
"""Where `kiln new` builds a repository, beneath the invocation directory."""


def stage(name: str) -> Path:
    """Create `.staging/<name>/{backend,frontend,workspace}`; return `workspace`.

    An existing copy is never reused: a failed run leaves it to be read.

    Raises:
        AppException: `.staging/<name>/` already exists.
    """
    staging = Path.cwd() / STAGING
    run = staging / name
    if run.exists():
        raise AppException("{} already exists; staging is never reused", run)
    staging.mkdir(exist_ok=True)
    # Anchor the rule so Nx's scanner does not ignore every descendant file.
    (staging / ".gitignore").write_text("/*\n", encoding="utf-8")
    for part in ("backend", "frontend", "workspace"):
        (run / part).mkdir(parents=True)
    return run / "workspace"


def remove(workspace: Path) -> None:
    """Remove the working copy that holds *workspace*, once `new` has succeeded.

    `.staging/` goes too when nothing but its `.gitignore` is left in it. A
    folder that cannot be removed is a warning, not an error: the new
    repository is complete by then.
    """
    run = workspace.parent
    staging = run.parent
    folder = run
    try:
        PathUtils.delete(run)
        if [path.name for path in staging.iterdir()] == [".gitignore"]:
            folder = staging
            PathUtils.delete(staging)
    except OSError as error:
        printing.warning("Could not remove {}: {}", folder, error)
