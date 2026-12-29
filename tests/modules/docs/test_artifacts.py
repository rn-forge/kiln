"""The `docs` module's artifacts: the seeded tree.

Also proves the five properties every concern module owes.
"""

from __future__ import annotations

from rn_forge.kiln.config import members

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import (
    module_findings,
    LIB_PACKAGES,
    actions as _actions,
    write_config,
)
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.commons.fs.hashing import ContentHash
from rn_forge.commons.generation import Action, ArtifactKind

from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.core.checks import generated
from rn_forge.kiln.modules.core.derived import managed_digest
from rn_forge.kiln.modules.docs import DOCS, generate, links
from rn_forge.kiln.modules.docs.artifacts import ADR_INDEX, SEEDS
from rn_forge.kiln.modules.docs.nav import NAV_BLOCK, build_nav
from rn_forge.kiln.modules.docs.scaffold import scaffold_adr_index
from rn_forge.kiln.modules.tasks import TASKS
from rn_forge.kiln.modules.instructions.scaffold import (
    scaffold as instructions_scaffold,
)
from rn_forge.kiln.constants import ArchetypeName, STATE_PATH
from rn_forge.kiln.composition.manager import load as load_config

ARCHETYPES = (
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_LIB,
)

RELEASING = "docs/runbooks/releasing.md"
RELEASING_REPO = "docs/runbooks/releasing-repo.md"

GROWN = {
    "docs/index.md",
    "docs/architecture/index.md",
    "docs/guides/index.md",
    "docs/runbooks/index.md",
    "docs/adr/index.md",
}
"""Seeded pages the goldens have since added their own entries to."""


def _seeds(archetype: str, release: str | None = None) -> tuple[str, ...]:
    """The seeds *archetype* carries.

    `python-lib` has no `docs/reference/`; only it has the adding-a-package runbook.
    The ADR index is scaffolded, not seeded, in every Python cell.
    """
    seeds = tuple(p for p in SEEDS if p != ADR_INDEX)
    if release == "none":
        seeds = tuple(p for p in seeds if p not in (RELEASING, RELEASING_REPO))
    if archetype == ArchetypeName.PYTHON_LIB:
        return tuple(p for p in seeds if not p.startswith("docs/reference/"))
    return tuple(p for p in seeds if p != "docs/runbooks/adding-a-package.md")


def _kind(path: str) -> ArtifactKind:
    managed = path.endswith("/_structure.md") or path == RELEASING
    return ArtifactKind.MANAGED if managed else ArtifactKind.SEEDED


def _root(tmp_path: Path, archetype: str = ArchetypeName.PYTHON_TOOL) -> Path:
    return write_config(
        tmp_path,
        archetype,
        name="demo",
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
    )


def _origin(root: Path, url: str) -> None:
    """Make *root* a Git worktree whose `origin` is *url*."""
    for args in (["init", "-q"], ["remote", "add", "origin", url]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _new(
    tmp_path: Path, archetype: str = ArchetypeName.PYTHON_TOOL, origin: str = ""
) -> Path:
    """Scaffold and apply into an empty directory, as `kiln new` will."""
    root = _root(tmp_path, archetype)
    if origin:
        _origin(root, origin)
    config = load_config(root)
    instructions_scaffold(root, config)
    scaffold_adr_index(root, config)
    cycle.apply(root)
    generate.generate(
        root, members(config) if archetype == ArchetypeName.PYTHON_LIB else ()
    )
    return root


def _codes(root: Path) -> list[str]:
    return sorted(f.code for f in module_findings("docs", load_config(root), root))


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_renders_exactly_the_module_s_template_inventory_row(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    artifacts = DOCS.artifacts(load_config(root), root)
    assert [(a.key, a.kind) for a in artifacts] == [
        ("mkdocs.yml", ArtifactKind.MANAGED),
        *((path, _kind(path)) for path in _seeds(archetype)),
        (f"{ADR_INDEX}#rn-forge kiln", ArtifactKind.BLOCK),
        *(
            (f"docs/adr/kiln/{name}.md", ArtifactKind.MANAGED)
            for name in (
                ("ARCH-0003",)
                if archetype == ArchetypeName.PYTHON_LIB
                else ("ARCH-0001", "ARCH-0002")
            )
        ),
        ("docs/adr/kiln/index.md", ArtifactKind.MANAGED),
    ]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_into_an_empty_directory_only_creates(tmp_path: Path, archetype: str) -> None:
    actions = _actions(_root(tmp_path, archetype), tmp_path)
    assert set(actions.values()) <= {Action.CREATE, Action.INSERT, Action.SKIP}
    assert all(
        actions[path] is Action.CREATE for path in _seeds(archetype)
    )  # managed too


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_a_second_apply_changes_nothing(tmp_path: Path, archetype: str) -> None:
    """Seeds report `SKIP` once present — the engine never inspects them."""
    root = _new(tmp_path, archetype)
    actions = _actions(root, tmp_path)
    expected = {
        path: Action.UNCHANGED if _kind(path) is ArtifactKind.MANAGED else Action.SKIP
        for path in _seeds(archetype)
    }
    assert {path: actions[path] for path in _seeds(archetype)} == expected
    assert {a for k, a in actions.items() if k not in SEEDS} <= {
        Action.UNCHANGED,
        Action.SKIP,
    }


def _normalized(text: str) -> str:
    """Drop the two identity lines a repo writes for itself."""
    text = re.sub(r"^site_name: .*$", "site_name: X", text, count=1, flags=re.M)
    return re.sub(
        r"^site_description: .*$", "site_description: X", text, count=1, flags=re.M
    )


def _provenance(text: str) -> str:
    """Drop the provenance line's kiln version, the only line that never matches."""
    return re.sub(
        r"^<!-- Generated by kiln .*? from",
        "<!-- Generated by kiln X from",
        text,
        count=1,
        flags=re.M,
    )


def _is_subsequence(needle: list[str], haystack: list[str]) -> bool:
    remaining = iter(haystack)
    return all(line in remaining for line in needle)


def test_checks_pass_on_the_rendered_output(tmp_path: Path) -> None:
    assert _codes(_new(tmp_path)) == []


_TABLE = "|  |  |\n| -- | -- |\n"
_EPIC = (
    "# E1 — Import\n\n{intro}" + _TABLE + "| **State** | Closed |\n"
    "| **Start Date** | 2026-01-01 |\n| **Closed Date** | 2026-02-01 |\n\n"
    "<!-- BEGIN derived features -->\n<!-- END derived features -->\n"
)
_FEATURE = (
    "# F1.1 — Read a file\n\n{intro}" + _TABLE + "| **State** | Closed |\n"
    "| **Parent** | [E1](index.md) |\n"
    "| **Iteration** | [Release 1](../../../../releases/R1-R10/release-1/index.md) |\n"
    "| **Start Date** | 2026-01-01 |\n| **Closed Date** | 2026-02-01 |\n"
    "| **Predecessors** | — |\n\n"
    "<!-- BEGIN derived stories -->\n<!-- END derived stories -->\n\n"
    "## S1.1.1 — Read one\n\n**State:** Closed (2026-02-01)\n\n{intro}"
    "**Acceptance:**\n\n- The file is read.\n"
)
_RELEASE = (
    "# Release 1 — First\n\n{intro}" + _TABLE + "| **Status** | planned |\n\n"
    "## Scope\n\n<!-- BEGIN derived scope -->\n<!-- END derived scope -->\n"
)
_STATUS = "**Status:** accepted (2026-01-01) · **Scope:** the importer"
_OLD_DECISION = (
    f"# ADR-0001 — Read files whole\n\n{_STATUS}\n\n## Decision\n\nWhole.\n\n"
    "## Consequences\n\nMemory.\n\n## Background\n\nOlder.\n"
)
_NEW_DECISION = _OLD_DECISION.replace(
    "## Decision", "## Context\n\nFiles are small.\n\n## Decision"
)


@pytest.mark.parametrize(
    ("intro", "decision"),
    [
        pytest.param("", _OLD_DECISION, id="old-shape"),
        pytest.param("Someone needs it.\n\n", _NEW_DECISION, id="new-shape"),
    ],
)
def test_apply_keeps_and_accepts_pages_in_either_shape(
    tmp_path: Path, intro: str, decision: str
) -> None:
    root = _new(tmp_path)
    docs = root / "docs"
    epic = docs / "specs/epics/E1-E10/E1-import"
    release = docs / "releases/R1-R10/release-1/index.md"
    pages = {
        epic / "index.md": _EPIC.format(intro=intro),
        epic / "F1.1-read-a-file.md": _FEATURE.format(intro=intro),
        release: _RELEASE.format(intro=intro),
        docs / "adr/ADR-0001.md": decision,
    }
    for path, text in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for index, link in (
        (docs / "adr/index.md", "ADR-0001.md"),
        (docs / "releases/index.md", "R1-R10/release-1/index.md"),
    ):
        text = index.read_text(encoding="utf-8")
        index.write_text(f"{text}\n- [First]({link})\n", encoding="utf-8")

    cycle.apply(root)
    generate.generate(root)

    assert _codes(root) == []
    for path, text in pages.items():
        written = path.read_text(encoding="utf-8")
        assert _without_regions(written) == _without_regions(text)


def _without_regions(text: str) -> str:
    return re.sub(r"(?s)<!-- BEGIN derived.*?<!-- END derived[^>]*-->", "", text)


def _structures(root: Path) -> dict[str, str]:
    """Every `_structure.md` *root*'s configuration renders, by path."""
    return {
        a.key: a.content
        for a in DOCS.artifacts(load_config(root), root)
        if a.key.endswith("_structure.md")
    }


def test_decision_rules_open_a_record_with_its_context(tmp_path: Path) -> None:
    rules = _structures(_root(tmp_path))["docs/adr/_structure.md"]
    shape = re.findall(r"^ *1\. `## (.+?)`", rules, flags=re.M)
    assert shape[:3] == ["Context", "Decision", "Consequences"]
    assert "Alternatives considered" in shape


@pytest.mark.parametrize("area", ["specs", "releases"])
def test_work_page_templates_introduce_the_page_before_its_table(
    tmp_path: Path, area: str
) -> None:
    rules = _structures(_root(tmp_path))[f"docs/{area}/_structure.md"]
    templates = [
        block
        for block in re.findall(r"(?s)```markdown\n(.*?)```", rules)
        if re.search(r"^\| \*\*(State|Status)\*\* ", block, flags=re.M)
    ]
    assert len(templates) == (2 if area == "specs" else 1)
    for template in templates:
        _title, introduction, *_ = template.split("\n\n")
        assert introduction.startswith("<")


@pytest.mark.parametrize("archetype", ARCHETYPES)
@pytest.mark.parametrize("work", [True, False])
def test_structure_files_link_only_to_pages_the_repository_has(
    tmp_path: Path, archetype: str, work: bool
) -> None:
    off = "" if work else "work = false"
    root = _config_root(tmp_path, archetype, docs_extra=off)
    config = load_config(root)
    present = {(root / a.key).resolve() for a in DOCS.artifacts(config, root)}
    for name, text in _structures(root).items():
        for link in links.local_paths(text):
            assert ((root / name).parent / link).resolve() in present, (name, link)


def test_structure_fails_on_a_missing_area(tmp_path: Path) -> None:
    root = _new(tmp_path)
    for page in (root / "docs" / "guides").iterdir():
        page.unlink()
    (root / "docs" / "guides").rmdir()
    assert "docs.missing-area" in _codes(root)


def test_nav_fails_on_an_unnavigated_page(tmp_path: Path) -> None:
    root = _new(tmp_path)
    (root / "docs" / "guides" / "setup.md").write_text("# Setup\n", encoding="utf-8")
    assert "docs.nav-stale" in _codes(root)


def test_site_fails_on_a_broken_link(tmp_path: Path) -> None:
    root = _new(tmp_path)
    (root / "docs" / "guides" / "index.md").write_text(
        "# Guides\n\n- [Gone](gone.md)\n", encoding="utf-8"
    )
    assert "docs.broken-link" in _codes(root)


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_mkdocs_build_strict_passes_on_the_rendered_tree(
    tmp_path: Path, archetype: str
) -> None:
    from mkdocs.commands.build import build
    from mkdocs.config import load_config

    root = _new(tmp_path / "repo", archetype)
    if archetype != ArchetypeName.PYTHON_LIB:
        # `python-api.md` documents the product's module, which `_new` leaves out.
        (root / "src" / "demo").mkdir(parents=True, exist_ok=True)
        (root / "src" / "demo" / "__init__.py").write_text(
            '"""Demo."""\n', encoding="utf-8"
        )
    if archetype == ArchetypeName.PYTHON_LIB:
        # The `monorepo` plugin is a docs-group dependency of the generated
        # repo, not of kiln; its own gate builds the real site.
        mkdocs = root / "mkdocs.yml"
        # Without it the packages' `!include` entries do not resolve either.
        lines = mkdocs.read_text(encoding="utf-8").replace("  - monorepo\n", "")
        mkdocs.write_text(
            "".join(
                line
                for line in lines.splitlines(keepends=True)
                if "!include" not in line and "Packages:" not in line
            ),
            encoding="utf-8",
        )
    build(
        load_config(
            str(root / "mkdocs.yml"), strict=True, site_dir=str(tmp_path / "site")
        )
    )
    assert (tmp_path / "site" / "index.html").is_file()


def test_an_edited_areas_yml_survives_and_is_what_the_check_reads(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path)
    areas = root / "docs" / "_areas.yml"
    edited = areas.read_text(encoding="utf-8") + "  - key: notes\n    title: Notes\n"
    areas.write_text(edited, encoding="utf-8")

    assert _actions(root, tmp_path)["docs/_areas.yml"] is Action.SKIP
    cycle.apply(root)
    assert areas.read_text(encoding="utf-8") == edited
    findings = module_findings("docs", load_config(root), root)
    assert any(
        f.code == "docs.missing-area" and Path(f.path or "").name == "notes"
        for f in findings
    )


def test_a_new_page_updates_only_the_nav_block(tmp_path: Path) -> None:
    root = _new(tmp_path)
    mkdocs = root / "mkdocs.yml"
    before = mkdocs.read_text(encoding="utf-8")
    (root / "docs" / "guides" / "setup.md").write_text("# Setup\n", encoding="utf-8")

    assert {
        k: a
        for k, a in _actions(root, tmp_path).items()
        if a not in (Action.UNCHANGED, Action.SKIP)
    } == {"mkdocs.yml": Action.UPDATE}

    assert generate.generate(root) == ([mkdocs], [])
    after = mkdocs.read_text(encoding="utf-8")
    assert "guides/setup.md" in (NAV_BLOCK.extract(after) or "")
    assert NAV_BLOCK.remove(after) == NAV_BLOCK.remove(before)
    assert _codes(root) == []


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_the_only_docs_block_is_kiln_s_adr_block(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    blocks = [
        a.key
        for a in DOCS.artifacts(load_config(root), root)
        if a.kind is ArtifactKind.BLOCK
    ]
    assert blocks == [f"{ADR_INDEX}#rn-forge kiln"]


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_structure_files_are_managed_and_indexes_and_areas_are_seeded(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    kinds = {a.key: a.kind for a in DOCS.artifacts(load_config(root), root)}
    seeds = _seeds(archetype)
    structures = [path for path in seeds if path.endswith("/_structure.md")]
    assert len(structures) == (7 if archetype == ArchetypeName.PYTHON_LIB else 8)
    assert all(kinds[path] is ArtifactKind.MANAGED for path in structures)
    others = [path for path in seeds if path not in (*structures, RELEASING)]
    assert kinds[RELEASING] is ArtifactKind.MANAGED
    assert "docs/_areas.yml" in others
    assert all(kinds[path] is ArtifactKind.SEEDED for path in others)


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_structure_files_carry_kiln_s_provenance_header(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    for artifact in DOCS.artifacts(load_config(root), root):
        first = artifact.content.splitlines()[0]
        if artifact.key == "mkdocs.yml":
            assert re.fullmatch(
                r"# Generated by kiln from \.rn-forge/kiln/config\.toml"
                r" — do not edit; run 'kiln apply'",
                first,
            )
        elif artifact.kind is ArtifactKind.MANAGED:
            assert re.fullmatch(
                r"<!-- Generated by kiln from \.rn-forge/kiln/config\.toml"
                r" — do not edit; run 'kiln apply' -->",
                first,
            ), artifact.key
        else:
            assert "Generated by kiln" not in first, artifact.key


def test_an_edited_structure_file_is_drift_and_an_edited_index_is_not(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path)
    structure = root / "docs" / "specs" / "_structure.md"
    index = root / "docs" / "specs" / "index.md"
    original = structure.read_text(encoding="utf-8")
    structure.write_text(original.replace("belongs", "belonged", 1), encoding="utf-8")
    index.write_text(index.read_text(encoding="utf-8") + "\nNote.\n", encoding="utf-8")

    actions = _actions(root, tmp_path)
    assert actions["docs/specs/_structure.md"] is Action.DRIFT
    assert actions["docs/specs/index.md"] is Action.SKIP


def _config_root(
    tmp_path: Path, archetype: str, extra: str = "", **kwargs: Any
) -> Path:
    return write_config(tmp_path, archetype, name="demo", tail=extra, **kwargs)


def _rendered_mkdocs(root: Path) -> str:
    artifacts = {a.key: a for a in DOCS.artifacts(load_config(root), root)}
    return artifacts["mkdocs.yml"].content


@pytest.mark.parametrize(
    ("archetype", "extra"),
    [
        (ArchetypeName.DOCS_SITE, {"sonar": False}),
        (ArchetypeName.NODE_LIB, {}),
    ],
)
def test_no_package_archetypes_render_no_mkdocstrings(
    tmp_path: Path, archetype: str, extra: dict[str, Any]
) -> None:
    body = _rendered_mkdocs(_config_root(tmp_path, archetype, **extra))
    assert "mkdocstrings" not in body
    assert "- search\n" in body
    assert YamlUtils.load(body.replace("!!python/name:", ""))["plugins"][0] == "search"


@pytest.mark.parametrize("archetype", sorted({*ARCHETYPES, ArchetypeName.PYTHON_LIB}))
def test_python_archetypes_keep_mkdocstrings(tmp_path: Path, archetype: str) -> None:
    extra = (
        {"packages": ["packages/a"]} if archetype == ArchetypeName.PYTHON_LIB else {}
    )
    body = _rendered_mkdocs(_config_root(tmp_path, archetype, **extra))
    assert "- mkdocstrings:\n" in body


@pytest.mark.parametrize(
    ("archetype", "extra", "paths"),
    [
        (ArchetypeName.PYTHON_APP, "", "[src]"),
        (ArchetypeName.PYTHON_TOOL, "", "[src]"),
        (
            ArchetypeName.PYTHON_APP,
            '\n[archetype."python-app"]\npackages = ["packages/core"]\n',
            "[src, packages/core/src]",
        ),
    ],
)
def test_other_archetypes_list_src_and_each_package_src(
    tmp_path: Path, archetype: str, extra: str, paths: str
) -> None:
    body = _rendered_mkdocs(_config_root(tmp_path, archetype, extra))
    assert f"paths: {paths}\n" in body
    assert "monorepo" not in body
    assert "snippets" not in body


def test_python_lib_adds_the_packages_area_and_the_package_docs_section(
    tmp_path: Path,
) -> None:
    def rendered(archetype: str) -> dict[str, str]:
        root = _config_root(tmp_path / archetype, archetype)
        return {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}

    lib, tool = rendered(ArchetypeName.PYTHON_LIB), rendered(ArchetypeName.PYTHON_TOOL)
    assert "key: packages" not in lib["docs/_areas.yml"]
    assert "## Package docs" in lib["docs/_structure.md"]
    assert "packages" not in tool["docs/_areas.yml"]
    assert "## Package docs" not in tool["docs/_structure.md"]


def test_python_lib_seeds_no_reference_area_and_the_others_keep_it(
    tmp_path: Path,
) -> None:
    def keys(archetype: str) -> set[str]:
        root = _config_root(tmp_path / archetype, archetype)
        return {a.key for a in DOCS.artifacts(load_config(root), root)}

    assert not {
        k for k in keys(ArchetypeName.PYTHON_LIB) if k.startswith("docs/reference/")
    }
    assert {"docs/reference/index.md", "docs/reference/_structure.md"} <= keys(
        ArchetypeName.PYTHON_APP
    )


DEV = "docs/guides/development.md"
DRIFT = "docs/runbooks/recovering-from-drift.md"
PY_API = "docs/reference/python-api.md"


def _seed_root(tmp_path: Path, archetype: str) -> Path:
    extra = (
        '\n[archetype."python-web-api"]\nbackend = "fastapi"\n'
        if archetype == ArchetypeName.PYTHON_WEB_API
        else ""
    )
    return _config_root(tmp_path, archetype, extra)


def _assert_python_api(page: str, module: str) -> None:
    assert page.startswith("# Python API\n")
    assert re.findall(r"^:::.*$", page, re.M) == [f"::: {module}"]


def _rendered(tmp_path: Path, archetype: str) -> dict[str, str]:
    root = _seed_root(tmp_path / archetype, archetype)
    return {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL]
)
def test_app_and_tool_seed_the_three_pages(tmp_path: Path, archetype: str) -> None:
    root = _seed_root(tmp_path, archetype)
    artifacts = {a.key: a for a in DOCS.artifacts(load_config(root), root)}
    for path in (DEV, DRIFT, PY_API):
        assert artifacts[path].kind is ArtifactKind.SEEDED, path
    _assert_python_api(artifacts[PY_API].content, "demo")


def test_the_module_is_the_name_with_underscores(tmp_path: Path) -> None:
    root = write_config(tmp_path, ArchetypeName.PYTHON_TOOL, name="my-demo-tool")
    artifacts = {a.key: a for a in DOCS.artifacts(load_config(root), root)}
    _assert_python_api(artifacts[PY_API].content, "my_demo_tool")


@pytest.mark.parametrize(
    "archetype", [ArchetypeName.PYTHON_LIB, ArchetypeName.PYTHON_WEB_API]
)
def test_lib_and_web_seed_two_pages(tmp_path: Path, archetype: str) -> None:
    root = _seed_root(tmp_path, archetype)
    artifacts = {a.key: a for a in DOCS.artifacts(load_config(root), root)}
    for path in (DEV, DRIFT):
        assert artifacts[path].kind is ArtifactKind.SEEDED, path
    assert PY_API not in artifacts
    has = "task build -- <package>" in artifacts[DEV].content
    assert has is (archetype == ArchetypeName.PYTHON_LIB)


@pytest.mark.parametrize("archetype", [*ARCHETYPES, ArchetypeName.PYTHON_WEB_API])
def test_indexes_link_the_pages(tmp_path: Path, archetype: str) -> None:
    pages = _rendered(tmp_path, archetype)
    lib = archetype == ArchetypeName.PYTHON_LIB
    assert "[Development](development.md)" in pages["docs/guides/index.md"]
    runbooks = pages["docs/runbooks/index.md"]
    assert "[Recovering From Drift](recovering-from-drift.md)" in runbooks
    assert ("[Adding A Package](adding-a-package.md)" in runbooks) is lib
    if lib:
        assert runbooks.index("adding-a-package.md") < runbooks.index(
            "recovering-from-drift.md"
        )
    reference = "- [Reference](reference/python-api.md)"
    assert (reference in pages["docs/index.md"]) is (
        archetype in (ArchetypeName.PYTHON_APP, ArchetypeName.PYTHON_TOOL)
    )


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_seeds_the_ideas_index_not_ideas_md(tmp_path: Path, archetype: str) -> None:
    root = _root(tmp_path, archetype)
    kinds = {a.key: a.kind for a in DOCS.artifacts(load_config(root), root)}
    assert kinds["docs/specs/ideas/index.md"] is ArtifactKind.SEEDED
    assert "docs/specs/ideas.md" not in kinds


# `mkdocs.yml` is a managed artifact rendered from the config.

STATE = Path(STATE_PATH.as_posix())


def _entry(root: Path, key: str) -> dict[str, object]:
    return json.loads((root / STATE).read_text(encoding="utf-8"))["entries"][key]


def _generated(root: Path) -> list[str]:
    return [f.code for f in generated.check(load_config(root), root)]


def _new_with(
    tmp_path: Path, docs_extra: str, archetype: str = ArchetypeName.PYTHON_TOOL
) -> Path:
    root = _config_root(tmp_path, archetype, "")
    config = root / ".rn-forge" / "kiln" / "config.toml"
    text = config.read_text(encoding="utf-8")
    config.write_text(
        text.replace("[docs]\n", "[docs]\n" + docs_extra),
        encoding="utf-8",
    )
    cycle.apply(root)
    generate.generate(root)
    return root


def _mkdocs_text(root: Path) -> str:
    return (root / "mkdocs.yml").read_text(encoding="utf-8")


def _with_nav_body(text: str, body: str) -> str:
    return NAV_BLOCK.render(text, body)


def test_provenance_header(tmp_path: Path) -> None:
    root = _new(tmp_path)
    text = _mkdocs_text(root)

    assert re.match(
        r"# Generated by kiln from \.rn-forge/kiln/config\.toml"
        r" — do not edit; run 'kiln apply'\n",
        text,
    )
    entry = _entry(root, "mkdocs.yml")
    assert set(entry) == set(_entry(root, "docs/specs/_structure.md"))
    assert entry["kind"] == "managed"
    assert entry["begin_marker"] is None
    assert entry["content_hash"] == managed_digest("mkdocs.yml", text)
    assert entry["content_hash"] != ContentHash.of(text)
    assert _generated(root) == []

    (root / "mkdocs.yml").write_text(
        text.replace("strict: true", "strict: false"), encoding="utf-8"
    )
    assert _generated(root) == ["artifact.drift"]


def test_nav_edit_is_not_drift(tmp_path: Path) -> None:
    root = _new(tmp_path)
    text = _mkdocs_text(root)

    (root / "mkdocs.yml").write_text(
        _with_nav_body(text, "    - Elsewhere: elsewhere.md\n"), encoding="utf-8"
    )
    assert _generated(root) == []

    for broken in (
        text.replace(NAV_BLOCK.begin + "\n", ""),
        text.replace(NAV_BLOCK.end + "\n", ""),
        text.replace(NAV_BLOCK.begin + "\n", "").replace(NAV_BLOCK.end + "\n", ""),
    ):
        (root / "mkdocs.yml").write_text(broken, encoding="utf-8")
        assert _generated(root) == ["artifact.drift"]


def test_site_dir_is_set_or_omitted(tmp_path: Path) -> None:
    root = _new_with(tmp_path / "set", 'site_dir = ".docs-site"\n')
    assert "\nsite_dir: .docs-site\n" in _mkdocs_text(root)

    root = _new_with(tmp_path / "unset", 'site_dir = ""\n')
    assert "site_dir" not in _mkdocs_text(root)


def _describe(root: Path, description: str) -> None:
    config = root / ".rn-forge" / "kiln" / "config.toml"
    text = config.read_text(encoding="utf-8")
    config.write_text(
        text.replace(
            "[repository]\n", f'[repository]\ndescription = "{description}"\n'
        ),
        encoding="utf-8",
    )


def test_the_repository_description_is_the_site_description(tmp_path: Path) -> None:
    root = _config_root(tmp_path, ArchetypeName.PYTHON_TOOL)
    _describe(root, "A description: with, punctuation.")
    cycle.apply(root)
    generate.generate(root)

    document = YamlUtils.load(_mkdocs_text(root).replace("!!python/name:", ""))
    assert document["site_description"] == "A description: with, punctuation."
    assert _mkdocs_text(root).count("site_description") == 1
    assert _generated(root) == []


def test_an_unset_description_renders_kilns_own(tmp_path: Path) -> None:
    root = _config_root(tmp_path, ArchetypeName.PYTHON_TOOL)

    assert (
        "site_description: demo — architecture, guides, and API reference.\n"
        in _rendered_mkdocs(root)
    )


def test_the_old_site_description_key_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _config_root(
        tmp_path,
        ArchetypeName.PYTHON_TOOL,
        '\n[docs.mkdocs]\nsite_description = "x"\n',
    )
    config = root / ".rn-forge" / "kiln" / "config.toml"
    before = config.read_bytes()
    monkeypatch.chdir(root)

    with pytest.raises(AppException, match=r"docs\.mkdocs\.site_description"):
        apply()

    assert config.read_bytes() == before


def test_docs_mkdocs_table(tmp_path: Path) -> None:
    root = _new_with(
        tmp_path,
        "\n[docs.mkdocs]\n"
        'plugins = ["glightbox"]\n'
        'markdown_extensions = ["toc"]\n'
        'extra_css = ["a.css"]\n'
        'theme = { logo = "x.png" }\n'
        'extra = { k = "v" }\n',
    )
    document = YamlUtils.load(_mkdocs_text(root).replace("!!python/name:", ""))

    assert document["plugins"][-1] == "glightbox"
    assert document["plugins"][0] == "search"
    assert document["markdown_extensions"][-1] == "toc"
    assert document["markdown_extensions"][0] == "admonition"
    assert document["extra_css"] == ["a.css"]
    assert document["extra"] == {"k": "v"}
    assert document["theme"]["logo"] == "x.png"
    assert document["theme"]["name"] == "material"
    assert _generated(root) == []


def test_unknown_mkdocs_key_is_refused(tmp_path: Path) -> None:
    for key in ("nav = []", 'repo_url = "x"', "theme = { palette = [] }"):
        root = _config_root(
            tmp_path / key[:3], ArchetypeName.PYTHON_TOOL, f"\n[docs.mkdocs]\n{key}\n"
        )
        with pytest.raises(AppException):
            load_config(root)

    allowed = (
        'plugins = ["a"]\nmarkdown_extensions = ["b"]\ntheme = { c = "d" }\n'
        'extra = { e = "f" }\nextra_css = ["g"]\nextra_javascript = ["h"]\n'
    )
    root = _config_root(
        tmp_path / "ok", ArchetypeName.PYTHON_TOOL, f"\n[docs.mkdocs]\n{allowed}"
    )
    load_config(root)


def test_site_dir_only_when_given(tmp_path: Path) -> None:
    root = _config_root(tmp_path, ArchetypeName.PYTHON_LIB, packages=LIB_PACKAGES)
    rendered = {a.key: a.content for a in TASKS.artifacts(load_config(root), root)}
    docs = rendered["tasks/docs.yml"]

    assert (
        "mkdocs build --strict{{if .CLI_ARGS}} --site-dir "
        '"{{.CLI_ARGS}}"{{end}}\n' in docs
    )
    assert "MKDOCS_SITE_DIR" not in docs
    assert docs.count('--site-dir "$site"') == 2


def test_nav_still_derived(tmp_path: Path) -> None:
    root = _new(tmp_path)
    (root / "docs" / "guides" / "setup.md").write_text("# Setup\n", encoding="utf-8")

    rendered = {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}
    assert "guides/setup.md" in (NAV_BLOCK.extract(rendered["mkdocs.yml"]) or "")
    assert "docs.nav-stale" in _codes(root)

    generate.generate(root)
    assert _codes(root) == []
    assert NAV_BLOCK.extract(_mkdocs_text(root)) == NAV_BLOCK.extract(
        {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}[
            "mkdocs.yml"
        ]
    )


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_add_page_cycle(tmp_path: Path, archetype: str) -> None:
    root = _new(tmp_path, archetype)
    (root / "docs" / "guides" / "new.md").write_text("# New\n", encoding="utf-8")
    index = root / "docs" / "guides" / "index.md"
    index.write_text(
        index.read_text(encoding="utf-8") + "\n- [New](new.md)\n", encoding="utf-8"
    )

    packages = (
        members(load_config(root)) if archetype == ArchetypeName.PYTHON_LIB else ()
    )
    generate.generate(root, packages)
    assert _generated(root) == []
    assert generate.stale(root, packages) == []
    state = (root / STATE).read_bytes()
    mkdocs = (root / "mkdocs.yml").read_bytes()

    for _ in range(2):
        assert {
            k: a
            for k, a in _actions(root, tmp_path).items()
            if a not in (Action.UNCHANGED, Action.SKIP)
        } == {}
        cycle.apply(root)
        assert (root / STATE).read_bytes() == state
        assert (root / "mkdocs.yml").read_bytes() == mkdocs


# The rendered `mkdocs.yml` carries what pykit's hand-written one needed.

GITHUB = "https://github.com/rn-forge/pykit.git"


def _mkdocs_origin(
    tmp_path: Path, origin: str, archetype: str = ArchetypeName.PYTHON_TOOL
) -> str:
    root = _config_root(tmp_path, archetype, "")
    if origin:
        _origin(root, origin)
    cycle.apply(root)
    return _mkdocs_text(root)


# The URLs come from `[repository] owner` and `name`, never from git.


@pytest.mark.parametrize(
    "origin", ["", GITHUB, "git@github.com:other/pykit.git", "https://gitlab.com/x/y"]
)
def test_mkdocs_urls_come_from_config(tmp_path: Path, origin: str) -> None:
    text = _mkdocs_origin(tmp_path, origin)

    assert "\nsite_url: https://rn-forge.github.io/demo/\n" in text
    assert "\nrepo_url: https://github.com/rn-forge/demo\n" in text


def test_mkdocs_urls_need_no_git(tmp_path: Path) -> None:
    root = _config_root(tmp_path, ArchetypeName.PYTHON_TOOL, "")
    assert not (root / ".git").exists()

    cycle.apply(root)

    assert "site_url: https://rn-forge.github.io/demo/\n" in _mkdocs_text(root)


def test_owner_is_the_configured_one(tmp_path: Path) -> None:
    root = _config_root(tmp_path, ArchetypeName.PYTHON_TOOL, "")
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("rn-forge", "some-owner"),
        encoding="utf-8",
    )

    cycle.apply(root)

    text = _mkdocs_text(root)
    assert "site_url: https://some-owner.github.io/demo/\n" in text
    assert "repo_url: https://github.com/some-owner/demo\n" in text


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_mermaid_fence(tmp_path: Path, archetype: str) -> None:
    text = _mkdocs_origin(tmp_path, "", archetype)

    assert text.count("- pymdownx.superfences") == 1
    assert (
        "  - pymdownx.superfences:\n"
        "      custom_fences:\n"
        "        - name: mermaid\n"
        "          class: mermaid\n"
        "          format: !!python/name:pymdownx.superfences.fence_code_format\n"
    ) in text


def test_rendered_site_builds_strictly(tmp_path: Path) -> None:
    from mkdocs.commands.build import build
    from mkdocs.config import load_config

    root = _new(tmp_path / "repo", ArchetypeName.PYTHON_TOOL, origin=GITHUB)
    (root / "src" / "demo").mkdir(parents=True, exist_ok=True)
    (root / "src" / "demo" / "__init__.py").write_text(
        '"""Demo."""\n', encoding="utf-8"
    )
    assert "site_url" in _mkdocs_text(root)

    build(
        load_config(
            str(root / "mkdocs.yml"), strict=True, site_dir=str(tmp_path / "site")
        )
    )
    assert (tmp_path / "site" / "index.html").is_file()


MKDOCSTRINGS_OPTIONS = {
    "docstring_style": "auto",
    "heading_level": 2,
    "inherited_members": True,
    "merge_init_into_class": True,
    "show_source": False,
    "show_root_heading": True,
    "show_symbol_type_heading": True,
    "show_symbol_type_toc": True,
}


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_mkdocstrings_options(tmp_path: Path, archetype: str) -> None:
    text = _mkdocs_origin(tmp_path, "", archetype)

    # The safe loader has no `!!python/name` constructor; the fence is not under test here.
    document = YamlUtils.load(text.replace("!!python/name:", ""))
    (handlers,) = [
        plugin["mkdocstrings"]
        for plugin in document["plugins"]
        if isinstance(plugin, dict) and "mkdocstrings" in plugin
    ]
    assert handlers["handlers"]["python"]["options"] == MKDOCSTRINGS_OPTIONS


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_release_structure_page_names_the_deferred_dependabot_heading(
    tmp_path: Path, archetype: str
) -> None:
    root = _root(tmp_path, archetype)
    page = {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}[
        "docs/releases/_structure.md"
    ]
    text = " ".join(page.split())
    assert "Dependabot" in text
    assert "`## Deferred Dependabot pull requests`" in text


@pytest.mark.parametrize("on", [True, False])
def test_releases_structure_names_the_evidence_page_when_recorded(
    tmp_path: Path, on: bool
) -> None:
    tail = "\n[ci.checks]\nrelease-evidence = true\n" if on else ""
    root = _config_root(tmp_path, ArchetypeName.PYTHON_TOOL, tail)
    rendered = {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}
    text = " ".join(rendered["docs/releases/_structure.md"].split())
    for phrase in (
        "`R<a>-R<b>/release-<n>/security.md`",
        "task release:evidence",
    ):
        assert (phrase in text) is on


def _release_pages(
    tmp_path: Path,
    archetype: str = ArchetypeName.PYTHON_TOOL,
    release: str | None = None,
    tail: str = "",
    **kwargs: Any,
) -> dict[str, str]:
    root = write_config(
        tmp_path,
        archetype,
        name="demo",
        release=release,
        tail=tail,
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
        **kwargs,
    )
    return {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}


def test_releasing_is_managed_and_the_companion_is_seeded(tmp_path: Path) -> None:
    root = _root(tmp_path)
    kinds = {a.key: a.kind for a in DOCS.artifacts(load_config(root), root)}
    assert kinds[RELEASING] is ArtifactKind.MANAGED
    assert kinds[RELEASING_REPO] is ArtifactKind.SEEDED


def test_releasing_carries_kiln_s_provenance_header(tmp_path: Path) -> None:
    first = _release_pages(tmp_path)[RELEASING].splitlines()[0]
    assert re.fullmatch(
        r"<!-- Generated by kiln from \.rn-forge/kiln/config\.toml"
        r" — do not edit; run 'kiln apply' -->",
        first,
    )
    assert "Generated by kiln" not in _release_pages(tmp_path / "b")[RELEASING_REPO]


def test_a_release_none_repo_renders_neither_page(tmp_path: Path) -> None:
    pages = _release_pages(tmp_path, release="none")
    assert RELEASING not in pages
    assert RELEASING_REPO not in pages
    assert "releasing" not in pages["docs/runbooks/index.md"]


def test_a_python_lib_names_the_package_tag_and_bump(tmp_path: Path) -> None:
    page = _release_pages(tmp_path, ArchetypeName.PYTHON_LIB, release="pypi")[RELEASING]
    assert "<package>-v<version>" in page
    assert "task version -- <patch|minor|major|x.y.z> <package>" in page


def test_a_pypi_repo_names_the_trusted_publisher(tmp_path: Path) -> None:
    pypi = _release_pages(tmp_path, ArchetypeName.PYTHON_LIB, release="pypi")[RELEASING]
    assert "trusted publisher" in pypi
    assert "PyPI" in pypi
    assert "RELEASE_APP_CLIENT_ID" not in pypi
    tag = _release_pages(tmp_path / "t")[RELEASING]
    assert "trusted publisher" not in tag


def test_the_evidence_step_appears_only_with_release_evidence(tmp_path: Path) -> None:
    on = _release_pages(
        tmp_path / "on", tail="\n[ci.checks]\nrelease-evidence = true\n"
    )[RELEASING]
    off = _release_pages(tmp_path / "off")[RELEASING]
    assert "task release:evidence -- <run-id> <n>" in on
    assert "release:evidence" not in off


def test_the_runbooks_index_links_both_pages_only_when_they_render(
    tmp_path: Path,
) -> None:
    on = _release_pages(tmp_path / "on")["docs/runbooks/index.md"]
    assert "[Releasing](releasing.md)" in on
    assert "[Releasing, this repository's steps](releasing-repo.md)" in on
    off = _release_pages(tmp_path / "off", release="none")["docs/runbooks/index.md"]
    assert "releasing" not in off


def test_an_edited_releasing_page_is_drift_and_an_edited_companion_is_not(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path)
    page = root / RELEASING
    companion = root / RELEASING_REPO
    page.write_text(
        page.read_text(encoding="utf-8").replace("Releasing", "Shipping", 1),
        encoding="utf-8",
    )
    companion.write_text(
        companion.read_text(encoding="utf-8") + "\nNote.\n", encoding="utf-8"
    )
    actions = _actions(root, tmp_path)
    assert actions[RELEASING] is Action.DRIFT
    assert actions[RELEASING_REPO] is Action.SKIP


@pytest.mark.parametrize(
    ("archetype", "release"),
    [
        (ArchetypeName.PYTHON_TOOL, None),
        (ArchetypeName.PYTHON_LIB, "pypi"),
        (ArchetypeName.NODE_LIB, None),
        (ArchetypeName.NODE_LIB, "npm"),
    ],
)
def test_the_releasing_page_names_no_tool_command(
    tmp_path: Path, archetype: str, release: str | None
) -> None:
    page = _release_pages(tmp_path, archetype, release=release)[RELEASING]
    fenced = re.findall(r"```\w*\n(.*?)```", page, flags=re.S)
    for block in fenced:
        for line in block.splitlines():
            assert not re.match(r"\s*(uv|pytest|ruff|mkdocs|kiln|pnpm)\b", line)


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB, ArchetypeName.NODE_LIB],
)
def test_releasing_names_the_stamped_heading(tmp_path: Path, archetype: str) -> None:
    release = "pypi" if archetype == ArchetypeName.PYTHON_LIB else None
    page = _release_pages(tmp_path, archetype, release=release)[RELEASING]
    assert "## [x.y.z] - YYYY-MM-DD" in page


@pytest.mark.parametrize(
    "archetype",
    [ArchetypeName.PYTHON_TOOL, ArchetypeName.PYTHON_LIB, ArchetypeName.NODE_LIB],
)
def test_releasing_carries_the_dependabot_steps(tmp_path: Path, archetype: str) -> None:
    release = "pypi" if archetype == ArchetypeName.PYTHON_LIB else None
    page = _release_pages(tmp_path, archetype, release=release)[RELEASING]
    assert "## Dependabot updates" in page
    assert page.index("## Dependabot updates") < page.index("## Cutting a release")
    assert "gh pr list --author app/dependabot --state open" in page
    assert "git merge --no-ff dependabot-<number>" in page
    assert "## Deferred Dependabot pull requests" in page


@pytest.mark.parametrize(
    ("archetype", "node"),
    [
        (ArchetypeName.PYTHON_TOOL, False),
        (ArchetypeName.PYTHON_LIB, False),
        (ArchetypeName.NODE_LIB, True),
        (ArchetypeName.PYTHON_WEB_APP, True),
    ],
)
def test_the_dependabot_lockfile_step_names_pnpm_only_for_a_node_repo(
    tmp_path: Path, archetype: str, node: bool
) -> None:
    kwargs: dict[str, Any] = {}
    if archetype == ArchetypeName.PYTHON_LIB:
        kwargs["release"] = "pypi"
    if archetype == ArchetypeName.PYTHON_WEB_APP:
        kwargs.update(backend="fastapi", frontend="angular")
    page = _release_pages(tmp_path, archetype, **kwargs)[RELEASING]
    for name in ("uv.lock", "pyproject.toml"):
        assert name in page
    for name in ("pnpm-lock.yaml", "package.json"):
        assert (name in page) is node


@pytest.mark.parametrize(
    "archetype",
    [
        ArchetypeName.PYTHON_TOOL,
        ArchetypeName.PYTHON_LIB,
        ArchetypeName.DOCS_SITE,
    ],
)
def test_the_development_guide_names_the_docs_port(
    tmp_path: Path, archetype: str
) -> None:
    docs_site = archetype == ArchetypeName.DOCS_SITE
    root = write_config(
        tmp_path,
        archetype,
        name="demo",
        docs_extra="port = 8090",
        sonar=False if docs_site else None,
        release="none" if docs_site else None,
        packages=LIB_PACKAGES if archetype == ArchetypeName.PYTHON_LIB else None,
    )
    rendered = {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}
    guide = rendered["docs/guides/development.md"]
    assert "http://127.0.0.1:8090" in guide
    assert "8080" not in guide
