"""A temporary copy of a repository that nothing can write out of."""

from __future__ import annotations

import itertools
import shutil
from pathlib import Path

__all__ = ["copy_repository"]


def copy_repository(root: Path, scratch: Path, not_copied: tuple[str, ...]) -> Path:
    """Copy the repository at *root* into *scratch*, keeping links as links.

    No link in the copy resolves to a path outside *scratch*. A link that leads
    out of the repository points at a copy of its target, made in *scratch*. It
    gets an empty directory when the target contains the repository or
    *scratch*, and a dangling path when the target is missing, a link loop, or
    neither a file nor a directory.

    Args:
        root: The repository root.
        scratch: An existing directory to copy into.
        not_copied: Name patterns left out of every copied directory; a link to
            a path left out leads to a missing path in the copy.

    Returns:
        The copy of *root*.

    Raises:
        OSError: A file cannot be read.
        shutil.Error: A directory cannot be copied.
    """
    copier = _Copier(root, scratch)
    for source, target in copier.pending:
        shutil.copytree(
            source,
            target,
            symlinks=True,
            ignore=shutil.ignore_patterns(*not_copied),
        )
        links = [
            folder / name
            for folder, directories, files in target.walk()
            for name in (*directories, *files)
            if (folder / name).is_symlink()
        ]
        for link in links:
            original = (source / link.relative_to(target)).resolve()
            link.unlink()
            link.symlink_to(copier.stand_in(original))
    return copier.copy


class _Copier:
    """Where each original is copied to."""

    def __init__(self, root: Path, scratch: Path) -> None:
        self.copy = scratch / "tree" / root.name
        source = root.resolve()
        self.pending: list[tuple[Path, Path]] = [(source, self.copy)]
        """Directories to copy; grows while it is iterated."""
        self._directories = {source: self.copy}
        self._files: dict[Path, Path] = {}
        self._numbers = itertools.count()
        self._linked = scratch / "linked"
        self._guarded = (source, scratch.resolve())

    def stand_in(self, original: Path) -> Path:
        """The path in the scratch directory that stands for *original*."""
        for source, target in self._directories.items():
            if original.is_relative_to(source):
                return target / original.relative_to(source)
        if original in self._files:
            return self._files[original]
        place = self._linked / str(next(self._numbers))
        if original.is_file():
            place.mkdir(parents=True)
            copy = place / original.name
            shutil.copy2(original, copy)
            self._files[original] = copy
            return copy
        if not original.is_dir():
            return place / "missing"
        if any(path.is_relative_to(original) for path in self._guarded):
            place.mkdir(parents=True)
        else:
            self._directories[original] = place
            self.pending.append((original, place))
        return place
