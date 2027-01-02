"""The code on which every test has passed, remembered in the repository's git folder.

A fingerprint is a hash of every file that git does not ignore and that is not
documentation, with the versions of Python and Node the tests ran on. One empty
file per fingerprint, in the git folder that all worktrees share, says that every
test passed on that code.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

from rn_forge.kiln.devops import ci, nx, proc, uv

PYTHON_VERSION = "import sys; print('%d.%d' % sys.version_info[:2])"


def _output(root: Path, *command: str) -> str:
    return proc.run(command, cwd=root, capture=True, check=True).stdout


def _roots(root: Path) -> list[str]:
    """Return the folders whose own `docs/` and Markdown count as documentation."""
    roots: list[str] = []
    if (root / uv.MANIFEST).is_file():
        roots += [p.dir for p in uv.load_workspace(root).packages.values()]
    if (root / "nx.json").is_file():
        roots += [p.root for p in nx.workspace(root).values()]
    return roots


def _node_major(root: Path) -> str:
    try:
        return _output(root, "node", "--version").partition(".")[0]
    except FileNotFoundError:
        return "none"


def _entry(path: Path) -> bytes:
    """Return a file's kind and content; a deleted file has neither."""
    if path.is_symlink():
        return b"link " + os.fsencode(path.readlink())
    if not path.exists():
        return b"deleted"
    kind = b"exec " if os.access(path, os.X_OK) else b"file "
    return kind + hashlib.sha256(path.read_bytes()).digest()


def fingerprint(root: Path) -> str | None:
    """Return the fingerprint of the code in `root`, or `None` when it has none."""
    try:
        listed = _output(
            root, "git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"
        )
        roots = _roots(root)
        digest = hashlib.sha256()
        if (root / uv.MANIFEST).is_file():
            command = ("uv", "run", "--no-sync", "python", "-c", PYTHON_VERSION)
            digest.update(_output(root, *command).encode())
        digest.update(_node_major(root).encode())
        for name in sorted(set(listed.split("\0")) - {""}):
            if not ci.docs_only([name], roots):
                digest.update(b"\0" + os.fsencode(name) + b"\0" + _entry(root / name))
    except OSError, ValueError, KeyError, subprocess.CalledProcessError:
        return None
    return digest.hexdigest()


def _marker(root: Path, key: str) -> Path:
    common = _output(root, "git", "rev-parse", "--git-common-dir").strip()
    return root / common / "kiln" / "tested" / key


def passed(root: Path, key: str) -> bool:
    """Return whether every test has passed on the code with this fingerprint."""
    return _marker(root, key).is_file()


def store(root: Path, key: str) -> bool:
    """Remember a pass, unless the code has changed since `key` was computed."""
    if fingerprint(root) != key:
        return False
    marker = _marker(root, key)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch()
    return True
