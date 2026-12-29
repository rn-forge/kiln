"""The check registry: every CI check kiln renders, validates and documents."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import TYPE_CHECKING

from rn_forge.commons.lang.models import StrictModel

from rn_forge.kiln.archetypes import Archetype, load
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.modules.cicd.policies import AuditPolicy, LicensePolicy

if TYPE_CHECKING:
    from rn_forge.kiln.modules.cicd.config import CiConfig

__all__ = [
    "CHECKS",
    "COLUMNS",
    "CiCheck",
    "Switch",
    "configured_names",
    "enabled",
    "enabled_names",
    "for_archetype",
    "name_cell",
    "render_matrix",
    "row_name",
    "table",
]


class Switch(StrEnum):
    """How a check is turned on."""

    STANDARD = "standard"
    DERIVED = "derived"
    CONFIGURED = "configured"


@dataclass(frozen=True)
class CiCheck:
    """One row of the checks matrix."""

    name: str
    verb: str | None
    archetypes: frozenset[str]
    switch: Switch
    key_note: str
    default: bool = True
    cells: Mapping[str, str] = field(default_factory=dict[str, str])
    job: str | None = None
    gates: bool = False
    policy: type[StrictModel] | None = None
    security: bool = False


COLUMNS: tuple[tuple[str, str], ...] = (
    ("lib", ArchetypeName.PYTHON_LIB),
    ("tool", ArchetypeName.PYTHON_TOOL),
    ("app", ArchetypeName.PYTHON_APP),
    ("web-api", ArchetypeName.PYTHON_WEB_API),
    ("web-app", ArchetypeName.PYTHON_WEB_APP),
    (ArchetypeName.NODE_LIB, ArchetypeName.NODE_LIB),
    (ArchetypeName.DOCS_SITE, ArchetypeName.DOCS_SITE),
)
"""The matrix's archetype columns: heading, archetype name."""

_ALL = frozenset(archetype for _, archetype in COLUMNS)


def _where(test: Callable[[Archetype], bool]) -> frozenset[str]:
    return frozenset(name for _, name in COLUMNS if test(load(name)))


_PY = _where(lambda m: m.python_product)
_CODE = _where(lambda m: m.layout != "docs")
_CODE_NAMES = frozenset(
    {
        "lint-imports",
        "kiln doctor",
        "pip-audit",
        "pnpm-audit",
        "dependency-review",
        "verify-release",
        "ci-ok",
        "licenses",
        "secret-scan",
        "internal-ranges",
        "umbrella-release",
        "release-evidence",
        "scorecard",
    }
)
_PLAIN_VERBS = frozenset({"action", "none"})


def _lib() -> frozenset[str]:
    return _where(lambda m: m.layout == "workspace")


def _std(
    name: str,
    verb: str | None,
    archetypes: frozenset[str],
    note: str = "S",
    **cells: str,
) -> CiCheck:
    by_archetype = {
        dict(COLUMNS)[column.replace("_", "-")]: cell for column, cell in cells.items()
    }
    return CiCheck(name, verb, archetypes, Switch.STANDARD, note, cells=by_archetype)


CHECKS: tuple[CiCheck, ...] = (
    replace(_std("ruff check and format", "lint", _PY), security=True),
    _std("pyright strict", "typecheck", _PY, lib="test"),
    _std("lint-imports", "lint", _PY),
    _std("Markdown, TOML and YAML formatting", "lint", _ALL),
    _std(
        "kiln doctor",
        "lint",
        _ALL,
        "S; `--full` per `[ci] doctor_full`, default `every-run`",
    ),
    _std("zizmor, actionlint", "lint", _ALL),
    replace(
        _std("pip-audit", "lint", _PY, "S; ignore list `[ci.checks] pip-audit`"),
        policy=AuditPolicy,
        security=True,
    ),
    replace(
        _std(
            "pnpm-audit",
            "`task node:lint:audit`",
            _where(lambda m: "node" in m.stack),
        ),
        security=True,
    ),
    replace(
        _std(
            "Nx lint, typecheck, test, build",
            "`task node:*`, `task ci:test`",
            _where(lambda m: "node" in m.stack),
        ),
        security=True,
    ),
    _std("pytest", "test", _PY, lib="test"),
    CiCheck(
        "Services, smoke, suites",
        "ci:*",
        _lib(),
        Switch.STANDARD,
        "D: a package declares them",
    ),
    _std("Adapters check", "ci:adapters", _lib()),
    CiCheck(
        "Docs strict build",
        "docs:build",
        _ALL,
        Switch.STANDARD,
        "D: every repository",
    ),
    _std("dependency-review", "action", _ALL),
    CiCheck(
        "Sonar",
        "`sonar` job",
        _CODE,
        Switch.STANDARD,
        "C: `[ci] sonar`, default `true`",
    ),
    CiCheck(
        "Release",
        "`release` job",
        _CODE,
        Switch.STANDARD,
        "C: `[ci] release`, default `tag-exists`; `pypi` for `python-lib`; "
        "`nx-dispatch` or `npm` for `node-lib`; `none`",
    ),
    CiCheck(
        "verify-release",
        "ci:verify-release",
        _CODE,
        Switch.STANDARD,
        "D: a release mode other than `none`",
    ),
    CiCheck(
        "Docs deploy",
        "`docs` job",
        _ALL,
        Switch.STANDARD,
        "D: every repository",
    ),
    _std("Package tarballs", "ci:smoke", _where(lambda m: m.layout == "node")),
    _std("ci-ok", None, _ALL),
    CiCheck(
        "licenses",
        "{stack}:lint:licenses",
        _CODE,
        Switch.CONFIGURED,
        "C: `[ci.checks] licenses`, default `true`; a table sets `deny` and `ignore`",
        policy=LicensePolicy,
        security=True,
    ),
    CiCheck(
        "secret-scan",
        "ci:secret-scan",
        _ALL,
        Switch.CONFIGURED,
        "C: `[ci.checks] secret-scan`, default `true`",
        job="secret-scan",
        gates=True,
        security=True,
    ),
    CiCheck(
        "internal-ranges",
        "ci:internal-ranges",
        _where(lambda m: m.layout in ("workspace", "node")),
        Switch.DERIVED,
        "D: two or more workspace members",
    ),
    CiCheck(
        "umbrella-release",
        "ci:release:umbrella",
        _CODE,
        Switch.CONFIGURED,
        "C: `[ci.checks] umbrella-release`, default `false`",
        default=False,
    ),
    CiCheck(
        "release-evidence",
        "ci:release:evidence",
        _CODE,
        Switch.CONFIGURED,
        "C: `[ci.checks] release-evidence`, default `false`",
        default=False,
        job="evidence",
    ),
    CiCheck(
        "scorecard",
        None,
        _ALL,
        Switch.CONFIGURED,
        "C: `[ci.checks] scorecard`, default `false`; public repositories only",
        default=False,
        job="scorecard",
        security=True,
    ),
)
"""Every check, in the order the matrix lists them. Only the rows from `licenses`
on are switched by the registry; the earlier rows carry their page note."""


def configured_names() -> frozenset[str]:
    """The names a repository can switch in `[ci.checks]`."""
    return frozenset(c.name for c in CHECKS if c.switch is Switch.CONFIGURED)


def for_archetype(archetype: str) -> list[CiCheck]:
    """The checks *archetype* runs, in registry order."""
    return [c for c in CHECKS if archetype in c.archetypes]


def enabled(check: CiCheck, ci: CiConfig, archetype: str, members: int) -> bool:
    """Whether *check* runs for a repository of *archetype* with *members* packages."""
    if archetype not in check.archetypes:
        return False
    if check.switch is Switch.CONFIGURED:
        value = ci.checks.get(check.name, check.default)
        return True if isinstance(value, dict) else bool(value)
    if check.name == "internal-ranges":
        layout = load(archetype).layout
        return layout == "node" or (layout == "workspace" and members >= 2)
    return True


def enabled_names(ci: CiConfig, archetype: str, members: int) -> frozenset[str]:
    """The names of every check that runs for *archetype* with *members* packages."""
    return frozenset(c.name for c in CHECKS if enabled(c, ci, archetype, members))


def name_cell(name: str) -> str:
    """A check name as a matrix cell: code-formatted when it names a code token."""
    return f"`{name}`" if name in _CODE_NAMES else name


def _verb_cell(verb: str | None, stack: str) -> str:
    if verb is None:
        return "none"
    if "`" in verb or verb in _PLAIN_VERBS:
        return verb
    return f"`task {verb.format(stack=stack)}`"


def _verb_cell_all(check: CiCheck) -> str:
    if check.verb is None or "{stack}" not in check.verb:
        return _verb_cell(check.verb, "python")
    stacks = {
        "node" if load(a).layout == "node" else "python" for a in check.archetypes
    }
    if stacks == {"node"}:
        return _verb_cell(check.verb, "node")
    if stacks == {"python"}:
        return _verb_cell(check.verb, "python")
    return (
        f"{_verb_cell(check.verb, 'python')}; "
        f"`node-lib`: {_verb_cell(check.verb, 'node')}"
    )


_NX = "Nx lint, typecheck, test, build"
_LOCAL_ONLY = "S, but not in CI"

_ROW_NAMES: Mapping[tuple[str, str], str] = {
    (_NX, "web"): "Nx lint and typecheck",
    (_NX, "node"): "Nx lint, test, build",
}
"""What a check covers in one layout's CI, where that is less than its name says."""

_ROW_VERBS: Mapping[tuple[str, str], str] = {
    (_NX, "web"): "`task lint`, `task typecheck`",
    (_NX, "node"): "`task ci:test`",
}

_ROW_NOTES: Mapping[tuple[str, str], str] = {
    ("pnpm-audit", "node"): _LOCAL_ONLY,
    ("licenses", "node"): (
        "C: `[ci.checks] licenses`, default `true`; a table sets `deny` and `ignore`. "
        "Not in CI"
    ),
    ("internal-ranges", "node"): "S",
}


def row_name(name: str, archetype: str) -> str:
    """The name of the check *name* as a cell of *archetype*'s own tables."""
    return _ROW_NAMES.get((name, load(archetype).layout), name_cell(name))


def _row(check: CiCheck, archetype: str) -> list[str]:
    """*check*'s row in *archetype*'s own matrix: public verbs, and what its CI runs."""
    key = (check.name, load(archetype).layout)
    verb = _ROW_VERBS.get(key)
    if verb is None:
        internal = check.name in ("licenses", "pnpm-audit")
        verb = _verb_cell("lint" if internal else check.verb, "")
    note = _ROW_NOTES.get(key, check.key_note)
    if check.name == "Release":
        default, *others = load(archetype).releases
        choices = " or ".join(f"`{mode}`" for mode in others)
        note = f"C: `[ci] release`, default `{default}`; the other {'choice is' if len(others) == 1 else 'choices are'} {choices}"
    return [row_name(check.name, archetype), verb, note]


def table(header: list[str], rows: list[list[str]]) -> str:
    """A Markdown table of *header* and *rows*."""
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("--" for _ in header) + " |",
        *("| " + " | ".join(row) + " |" for row in rows),
    ]
    return "\n".join(lines)


def render_matrix(archetype: str | None) -> str:
    """The checks matrix as a Markdown table.

    Args:
        archetype: `None` for every archetype, one column each; or an archetype
            name for its rows only, saying what that archetype's CI runs.
    """
    if archetype is None:
        rows = [
            [
                name_cell(c.name),
                _verb_cell_all(c),
                *(
                    c.cells.get(a, "yes") if a in c.archetypes else ""
                    for _, a in COLUMNS
                ),
                c.key_note,
            ]
            for c in CHECKS
        ]
        header = ["Check", "Verb", *(h for h, _ in COLUMNS), "Switch and key"]
        return table(header, rows)
    rows = [_row(c, archetype) for c in for_archetype(archetype)]
    return table(["Check", "Verb", "Switch and key"], rows)
