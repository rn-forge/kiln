"""`rn-forge-deps` — the archetype's rn-forge dependency contract.

Seven rules, all read from `pyproject.toml`:

1. **Required.** Every distribution in the archetype's required set is a
   runtime dependency of at least one distributable in this repo.
2. **Allowed.** No `rn-forge-*` distribution outside the allowed set appears
   anywhere — dependencies, optional dependencies or dependency groups. A
   workspace member of this repo is exempt: it is this repo's own package, not
   an external kit.
3. **Pinned or ranged, and in the published metadata.** Every rn-forge
   requirement is a PEP 508 direct URL naming a tag or a rev, or a version range
   with a ceiling resolved from PyPI. It
   is never a `[tool.uv.sources]` entry (a local override that does not survive
   into a built wheel). A workspace member may carry a `{ workspace = true }`
   source and may be named bare in a dependency group, which never reaches a
   wheel; in `dependencies` it still needs the URL or a range.
4. **No pykit index.** No root declares pykit's Pages index.
5. **At the pin table.** A floor below kiln's pin table is a warning: the
   repository has not taken this kiln's pykit floors.
6. **Kiln stays out of the lock.** `rn-forge-kiln` in any dependency,
   optional dependency or dependency group is an error, because kiln runs from
   `[kiln] ref` in its own environment. The root project's own
   `[project] name` is not a dependency, so kiln's own repository passes.
7. **A replaced dependency warns.** A direct dependency on a third-party
   distribution that an rn-forge package the repository declares (at a floor
   that ships the replacement) replaces is a warning, not an error: a
   repository may declare one only to pin its version.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from packaging.utils import canonicalize_name
from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils, ListUtils

from rn_forge.kiln import archetypes
from rn_forge.kiln.archetypes import RN_FORGE_PREFIX
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.python import replacements

__all__ = ["CODE", "NAME", "check", "declared_floors"]

NAME = "rn-forge-deps"
CODE = "deps"

# A PEP 508 requirement's distribution name: everything before the first extra,
# specifier, marker or whitespace. `rn-forge-django[codegen]>=0.2` → `rn-forge-django`.
REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
# A git URL carrying a ref: `git+https://host/org/repo@<ref>`, with the ref
# ending at the `#subdirectory=` fragment if there is one.
PINNED_GIT_URL = re.compile(r"^git\+[^@\s]+@[^#\s]+")
# A requirement naming a `[codegen]` extra, among possibly other extras.
CODEGEN_EXTRA = re.compile(r"^\s*[A-Za-z0-9][A-Za-z0-9._-]*\[[^\]]*\bcodegen\b[^\]]*\]")

# The version specifier after a requirement's name and extras, up to a marker.
# `rn-forge-web[auth]>=0.2.1,<0.3; python_version>"3"` → `>=0.2.1,<0.3`.
SPECIFIER = re.compile(r"^\s*[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[^\]]*\])?\s*([^;@]*)")

_PYKIT_INDEX = "https://rn-forge.github.io/pykit/simple/"
"""pykit's retired Pages index."""

KILN = "rn-forge-kiln"
"""The generator itself: never a dependency of the repo it runs beside."""


def distribution(requirement: str) -> str:
    """The normalized distribution name a PEP 508 requirement names."""
    match = REQUIREMENT_NAME.match(requirement)
    return canonicalize_name(match.group(1)) if match else ""


def _specifier(requirement: str) -> str:
    """The version specifier a requirement carries, or "" when it has none."""
    match = SPECIFIER.match(requirement)
    return match.group(1).strip() if match else ""


def _has_ceiling(specifier: str) -> bool:
    """Whether a clause of *specifier* caps the version: `<...` or `==...`."""
    return any(
        clause.strip().startswith(("<", "==")) for clause in specifier.split(",")
    )


def governed(name: str) -> bool:
    """Whether the contract applies to distribution *name*."""
    name = canonicalize_name(name)
    return name.startswith(RN_FORGE_PREFIX) and name != KILN


def runtime_dependencies(document: dict[str, object]) -> list[str]:
    """`[project] dependencies` — what a consumer of this package would install."""
    return DictUtils.get_strings(document, "project.dependencies")


def workspace_members(config: KilnConfig, root: Path) -> frozenset[str]:
    """The normalized `[project] name` of each package under `config.packages`."""
    found: set[str] = set()
    for package in config.packages:
        path = root / package / "pyproject.toml"
        if not path.exists():
            continue
        name = DictUtils.get_mapping(DocumentUtils.read(path), "project").get("name")
        if isinstance(name, str):
            found.add(distribution(name))
    return frozenset(found)


def published_dependencies(document: dict[str, object]) -> list[str]:
    """Runtime and optional-dependency requirements — what a wheel carries."""
    found = list(runtime_dependencies(document))
    optional = DictUtils.get_mapping(document, "project.optional-dependencies")
    for group in optional.values():
        found.extend(ListUtils.as_strings(group))
    return found


def group_dependencies(document: dict[str, object]) -> list[str]:
    """Every dependency-group requirement, flattened."""
    found: list[str] = []
    for group in DictUtils.get_mapping(document, "dependency-groups").values():
        found.extend(ListUtils.as_strings(group))
    return found


def every_dependency(document: dict[str, object]) -> list[str]:
    """Published and dependency-group requirements, flattened.

    A dependency group is still a dependency: a kit that a repo installs only
    to develop with is still a coupling to that kit.
    """
    return [*published_dependencies(document), *group_dependencies(document)]


def declared_floors(document: Mapping[str, object]) -> dict[str, str]:
    """The highest declared lower bound of each rn-forge distribution."""
    floors: dict[str, str] = {}
    for requirement in every_dependency(dict(document)):
        name = distribution(requirement)
        floor = archetypes.floor(requirement)
        if floor is None or not name.startswith(RN_FORGE_PREFIX):
            continue
        current = floors.get(name)
        if current is None or archetypes.version_key(floor) > archetypes.version_key(
            current
        ):
            floors[name] = floor
    return floors


def _check_kiln_not_in_lock(label: str, document: dict[str, object]) -> list[Finding]:
    """`rn-forge-kiln` in any dependency list puts kiln's own tree in the lock."""
    lists: dict[str, list[str]] = {
        "dependencies": runtime_dependencies(document),
        **{
            f"optional-dependencies.{name}": ListUtils.as_strings(group)
            for name, group in DictUtils.get_mapping(
                document, "project.optional-dependencies"
            ).items()
        },
        **{
            f"dependency-groups.{name}": ListUtils.as_strings(group)
            for name, group in DictUtils.get_mapping(
                document, "dependency-groups"
            ).items()
        },
    }
    return [
        Finding(
            f"{CODE}.kiln-in-lock",
            Severity.ERROR,
            f"{KILN} is in {group}; kiln runs from [kiln] ref, so remove it",
            path=label,
        )
        for group, requirements in lists.items()
        if any(distribution(r) == KILN for r in requirements)
    ]


def _check_allowed(
    label: str,
    document: dict[str, object],
    allowed: tuple[str, ...],
    members: frozenset[str],
) -> list[Finding]:
    permitted = {canonicalize_name(name) for name in allowed} | members
    return [
        Finding(
            f"{CODE}.not-allowed",
            Severity.ERROR,
            f"depends on `{distribution(requirement)}`, which is not in this "
            f"archetype's allowed set {sorted(permitted)} — an rn-forge kit is "
            f"a subprocess, never a dependency",
            path=label,
        )
        for requirement in every_dependency(document)
        if governed(distribution(requirement))
        and distribution(requirement) not in permitted
    ]


def _check_source(
    label: str, document: dict[str, object], members: frozenset[str]
) -> list[Finding]:
    """Every rn-forge requirement carries a pinned source or a bounded range."""
    findings: list[Finding] = []
    published = published_dependencies(document)
    grouped = [
        r for r in group_dependencies(document) if distribution(r) not in members
    ]
    for requirement in (*published, *grouped):
        name = distribution(requirement)
        if not governed(name):
            continue
        url = requirement.partition(" @ ")[2].strip()
        if url:
            if not PINNED_GIT_URL.match(url):
                findings.append(
                    Finding(
                        f"{CODE}.unpinned",
                        Severity.ERROR,
                        f"`{name}` resolves to {url!r}, which names no tag or rev "
                        f"— pin it, or the build changes without the repo changing",
                        path=label,
                    )
                )
            continue
        spec = _specifier(requirement)
        if spec and _has_ceiling(spec):
            continue
        if spec:
            findings.append(
                Finding(
                    f"{CODE}.no-ceiling",
                    Severity.ERROR,
                    f"`{name}` is declared as {spec!r}, which has no ceiling — "
                    f"add the next breaking version, e.g. <0.8 (kiln ADR-0018)",
                    path=label,
                )
            )
        else:
            findings.append(
                Finding(
                    f"{CODE}.not-direct",
                    Severity.ERROR,
                    f"`{name}` is declared without a direct URL or a version "
                    f"range — a [tool.uv.sources] override does not survive into "
                    f"a built wheel, so a consumer of this package could not "
                    f"resolve it",
                    path=label,
                )
            )
    return findings


def _check_no_codegen_in_runtime(
    label: str, document: dict[str, object]
) -> list[Finding]:
    """A framework's `[codegen]` extra is a dev-only entry-point group, never a
    runtime dependency: kiln discovers generators in the environment it runs
    in, never the one the application ships."""
    return [
        Finding(
            f"{CODE}.codegen-runtime",
            Severity.ERROR,
            f"`{distribution(requirement)}` declares its [codegen] extra in "
            f"[project] dependencies — move it to a dependency group",
            path=label,
        )
        for requirement in runtime_dependencies(document)
        if governed(distribution(requirement)) and CODEGEN_EXTRA.match(requirement)
    ]


def _is_workspace_source(name: str, source: object, members: frozenset[str]) -> bool:
    return (
        distribution(name) in members
        and isinstance(source, dict)
        and cast("dict[str, object]", source).get("workspace") is True
    )


def _check_no_shadowing_source(
    label: str, document: dict[str, object], members: frozenset[str]
) -> list[Finding]:
    """A [tool.uv.sources] entry for an rn-forge package hides the real one.

    It would resolve locally and silently disagree with what the wheel says,
    which is the failure this whole rule exists to prevent.
    """
    return [
        Finding(
            f"{CODE}.shadowing-source",
            Severity.ERROR,
            f"[tool.uv.sources.{name}] overrides an rn-forge dependency — "
            f"remove it and pin the URL in `dependencies` instead",
            path=label,
        )
        for name, source in DictUtils.get_mapping(document, "tool.uv.sources").items()
        if governed(name) and not _is_workspace_source(name, source, members)
    ]


def _declares_index(document: dict[str, object]) -> bool:
    """Whether `[[tool.uv.index]]` lists pykit's index."""
    return any(
        DictUtils.as_mapping(entry).get("url") == _PYKIT_INDEX
        for entry in DictUtils.get_list(document, "tool.uv.index")
    )


def check(config: KilnConfig, root: Path) -> list[Finding]:
    """Hold every `pyproject.toml` in the repo to the archetype's contract."""
    archetype = archetypes.for_config(config)
    members = workspace_members(config, root)
    declared: set[str] = set()
    root_document: dict[str, object] = {}
    findings: list[Finding] = []

    for relative in archetypes.pyproject_paths(config):
        label = relative.as_posix()
        path = root / relative
        if not path.exists():
            findings.append(_missing(label))
            continue
        document = DocumentUtils.read(path)
        findings.extend(
            _check_document(
                label, document, tuple(archetype.dependencies.allowed), members
            )
        )
        if relative == Path("pyproject.toml"):
            root_document = document
        declared.update(distribution(r) for r in runtime_dependencies(document))

    if _declares_index(root_document):
        findings.append(_retired_index())
    if config.archetype == "python-lib" and not config.packages:
        return findings
    findings.extend(_required_missing(archetype, declared, members))
    return findings


def _missing(label: str) -> Finding:
    return Finding(
        f"{CODE}.pyproject-missing",
        Severity.ERROR,
        "not found — the archetype expects it",
        path=label,
    )


def _check_behind(
    label: str, document: dict[str, object], members: frozenset[str]
) -> list[Finding]:
    """Warn when a governed requirement's floor is below the pin table."""
    findings: list[Finding] = []
    for requirement in every_dependency(document):
        name = distribution(requirement)
        if (
            not governed(name)
            or name in members
            or name not in archetypes.RN_FORGE_TAGS
        ):
            continue
        floor = archetypes.floor(requirement)
        if floor is None:
            continue
        table = archetypes.RN_FORGE_TAGS[name].rpartition("-v")[2]
        if archetypes.version_key(floor) < archetypes.version_key(table):
            findings.append(
                Finding(
                    f"{CODE}.behind",
                    Severity.WARNING,
                    f"`{name}` has floor {floor}, below kiln's pin table ({table}) — "
                    f"run `task kiln:upgrade` to move it",
                    path=label,
                )
            )
    return findings


def _check_replaced(label: str, document: dict[str, object]) -> list[Finding]:
    """Warn on a direct dependency that a declared rn-forge package replaces."""
    entries = replacements.applicable(
        replacements.load_map(), declared_floors(document)
    )
    replaced = {
        canonicalize_name(entry.distribution): entry
        for entry in entries
        if entry.distribution
    }
    return [
        Finding(
            f"{CODE}.replaced",
            Severity.WARNING,
            f"declares `{distribution(requirement)}` directly; use `{entry.use}` from "
            f"`{entry.package}` >= {entry.since}",
            path=label,
        )
        for requirement in every_dependency(document)
        if (entry := replaced.get(canonicalize_name(distribution(requirement))))
    ]


def _check_document(
    label: str,
    document: dict[str, object],
    allowed: tuple[str, ...],
    members: frozenset[str],
) -> list[Finding]:
    """The findings for one `pyproject.toml`, in the order the checks run."""
    return [
        *_check_allowed(label, document, allowed, members),
        *_check_kiln_not_in_lock(label, document),
        *_check_source(label, document, members),
        *_check_no_shadowing_source(label, document, members),
        *_check_no_codegen_in_runtime(label, document),
        *_check_behind(label, document, members),
        *_check_replaced(label, document),
    ]


def _retired_index() -> Finding:
    return Finding(
        f"{CODE}.pykit-index",
        Severity.ERROR,
        f"pyproject.toml declares pykit's retired index ({_PYKIT_INDEX}); "
        f"delete the [[tool.uv.index]] table, and the next `task setup` "
        f"re-locks from PyPI",
        path="pyproject.toml",
    )


def _required_missing(
    archetype: archetypes.Archetype, declared: set[str], members: frozenset[str]
) -> list[Finding]:
    return [
        Finding(
            f"{CODE}.required-missing",
            Severity.ERROR,
            f"this archetype requires a dependency on `{name}`, and no "
            f"distributable in this repo declares one",
            path="pyproject.toml",
        )
        for name in archetype.dependencies.required
        if canonicalize_name(name) not in declared and distribution(name) not in members
    ]
