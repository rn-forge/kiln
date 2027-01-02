"""Version, requirement and npm range parsing, built on `packaging`."""

from __future__ import annotations

import re

from packaging.requirements import InvalidRequirement, Requirement
from packaging.version import InvalidVersion, Version

__all__ = [
    "ceiling",
    "floor",
    "git_url",
    "has_ceiling",
    "is_pinned_git",
    "key",
    "npm_range",
    "requirement",
    "specifier",
]

_PINNED_GIT_URL = re.compile(r"^git\+[^@\s]+@[^#\s]+")
_TAG_VERSION = re.compile(r"-v(\d+\.\d+\.\d+)")
_NPM_RANGE = re.compile(r"^(\^|~|>=)?(\d+\.\d+\.\d+)$")
_LOWER_BOUNDS = (">=", "==", "~=")
_UPPER_BOUNDS = ("<", "<=", "==", "===")


def key(version: str) -> Version:
    """The comparable form of *version*; `0.10` equals `0.10.0`."""
    return Version(version)


def ceiling(version: str) -> str:
    """The next breaking version after *version*: the next minor before 1.0, the next major after."""
    v = Version(version)
    return f"0.{v.minor + 1}" if v.major == 0 else str(v.major + 1)


def requirement(text: str) -> Requirement | None:
    """The parsed PEP 508 requirement *text*, or None when it does not parse."""
    try:
        return Requirement(text)
    except InvalidRequirement:
        return None


def floor(text: str) -> str | None:
    """The lower bound a requirement or git tag declares, as written, if any."""
    req = requirement(text)
    if req is None:
        return None
    if req.url:
        if not req.url.startswith("git+"):
            return None
        match = _TAG_VERSION.search(req.url.partition("#")[0].rpartition("@")[2])
        return match.group(1) if match else None
    bounds: list[tuple[Version, str]] = []
    for clause in req.specifier:
        if clause.operator in _LOWER_BOUNDS:
            try:
                bounds.append((key(clause.version), clause.version))
            except InvalidVersion:
                continue
    return max(bounds, key=lambda bound: bound[0])[1] if bounds else None


def specifier(text: str) -> str:
    """The version specifier *text* carries, or "" when it has none or does not parse."""
    req = requirement(text)
    return str(req.specifier) if req else ""


def has_ceiling(text: str) -> bool:
    """Whether a clause of *text* caps the version: `<`, `<=`, `==` or `===`."""
    req = requirement(text)
    return req is not None and any(s.operator in _UPPER_BOUNDS for s in req.specifier)


def git_url(text: str) -> str | None:
    """The direct URL *text* names, or None."""
    req = requirement(text)
    return req.url if req else None


def is_pinned_git(url: str) -> bool:
    """Whether *url* is a git URL that names a ref."""
    return _PINNED_GIT_URL.match(url) is not None


def npm_range(spec: str) -> tuple[str, str] | None:
    """The `(operator, version)` of a `^`, `~`, `>=` or bare npm version, or None."""
    match = _NPM_RANGE.match(spec.strip())
    return (match.group(1) or "", match.group(2)) if match else None
