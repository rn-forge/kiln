"""The artifacts `docs` renders: the managed `_structure.md` rules and the seeded rest of the docs tree."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from rn_forge.commons.fs.documents import YamlUtils
from rn_forge.commons.generation import Artifact, ArtifactKind
from rn_forge.commons.generation.templated import TemplateArtifact, render_artifacts
from rn_forge.commons.text.templates import TemplateEngine

from rn_forge.kiln.config import (
    KilnConfig,
    docs_members,
    members,
    package_module,
    release_group,
)
from rn_forge.kiln.modules.core.architecture import records_for
from rn_forge.kiln.modules.core.derived import NAV_BLOCK
from rn_forge.kiln.modules.core.settle import DerivedArtifact
from rn_forge.kiln.modules.docs import architecture
from rn_forge.kiln.modules.docs.nav import build_nav

__all__ = ["ADR_INDEX", "SEEDS", "render", "seed_context"]

SEEDS = (
    "docs/_areas.yml",
    "docs/_structure.md",
    "docs/index.md",
    "docs/architecture/_structure.md",
    "docs/architecture/index.md",
    "docs/guides/_structure.md",
    "docs/guides/index.md",
    "docs/guides/development.md",
    "docs/runbooks/_structure.md",
    "docs/runbooks/index.md",
    "docs/runbooks/adding-a-package.md",
    "docs/runbooks/recovering-from-drift.md",
    "docs/runbooks/releasing.md",
    "docs/runbooks/releasing-repo.md",
    "docs/releases/_structure.md",
    "docs/releases/index.md",
    "docs/specs/_structure.md",
    "docs/specs/index.md",
    "docs/specs/ideas/index.md",
    "docs/specs/epics/index.md",
    "docs/reference/_structure.md",
    "docs/reference/index.md",
    "docs/reference/python-api.md",
    "docs/adr/_structure.md",
    "docs/adr/index.md",
)
"""Every docs path, each rendered from `templates/<path>.j2`; `_structure.md` is managed."""

ADR_INDEX = "docs/adr/index.md"
"""The seeded ADR index; a repo with architecture records scaffolds it instead."""

_ADD_PACKAGE = "docs/runbooks/adding-a-package.md"
_PYTHON_API = "docs/reference/python-api.md"
_RELEASING = "docs/runbooks/releasing.md"
_RELEASING_REPO = "docs/runbooks/releasing-repo.md"

_WORK_SEEDS = ("docs/specs/", "docs/releases/")
"""The seed prefixes of the work-item model."""

_EXCLUDED: dict[str, tuple[str, ...]] = {
    "workspace": ("docs/reference/",),
    "single": (_ADD_PACKAGE,),
}
"""The seed prefixes each layout does not carry; any other skips both
the add-a-package runbook and the Python API reference."""


def render(config: KilnConfig, root: Path) -> list[Artifact]:
    """Render `mkdocs.yml` and the seeded docs tree, at *root*."""
    engine = TemplateEngine.cached(package="rn_forge.kiln.modules.docs")
    context = seed_context(config)
    scaffolded = ADR_INDEX if records_for(config) else None
    skipped = _EXCLUDED.get(config.manifest.layout, (_ADD_PACKAGE, _PYTHON_API))
    rendered = render_artifacts(
        engine,
        context,
        [
            TemplateArtifact(
                path,
                _kind(path, config.docs.work),
                enabled=_in_work_model(config, root, path)
                and not path.startswith(skipped)
                and path != scaffolded
                and (
                    path not in (_RELEASING, _RELEASING_REPO)
                    or config.release != "none"
                ),
            )
            for path in SEEDS
        ],
    )
    return [
        _mkdocs_yml(engine, config, root),
        *rendered,
        *architecture.render(config, engine),
    ]


def seed_context(config: KilnConfig) -> dict[str, object]:
    """The template context every seeded docs page renders with."""
    manifest = config.manifest
    workspace = manifest.layout == "workspace"
    node_lib = manifest.layout == "node"
    independent = node_lib and release_group(config) == "independent"
    return {
        "name": config.name,
        "archetype": config.archetype,
        "module": package_module(config),
        "release_evidence": "release-evidence" in config.ci_checks,
        "release": config.release,
        "release_group": release_group(config),
        "work": config.docs.work,
        "docs_port": config.docs.port,
        "workspace": workspace,
        "node_lib": node_lib,
        "node": manifest.frontend or node_lib,
        "umbrella_release": "umbrella-release" in config.ci_checks,
        "release_tag": "<package>-v<version>"
        if workspace or independent
        else "v<version>",
        "bump_command": "task version -- <patch|minor|major|x.y.z>"
        + (" <package>" if workspace else " <project>" if independent else ""),
    }


def _mkdocs_yml(engine: TemplateEngine, config: KilnConfig, root: Path) -> Artifact:
    """`mkdocs.yml`, rendered whole; the nav fence holds the nav of the tree as it is."""
    extra = config.docs.mkdocs
    packages = docs_members(config)
    sources = (
        ["packages/*/src"]
        if config.manifest.layout == "workspace"
        else ["src", *(f"{package}/src" for package in members(config))]
    )
    description = (
        config.document.repository.description
        or f"{config.name} — architecture, guides, and API reference."
    )
    text = engine.render(
        "mkdocs.yml.j2",
        {
            "name": config.name,
            "site_url": f"https://{config.owner}.github.io/{config.name}/",
            "repo_url": f"https://github.com/{config.owner}/{config.name}",
            "archetype": config.archetype,
            "python_product": config.manifest.python_product,
            "source_paths": ", ".join(sources),
            "site_dir": config.docs.site_dir,
            "site_description_line": _yaml({"site_description": description}).rstrip(),
            "theme_extra": _indent(_yaml(extra.theme)) if extra.theme else "",
            "plugins_extra": _indent(_yaml(extra.plugins)),
            "markdown_extensions_extra": _indent(_yaml(extra.markdown_extensions)),
            "top_level_extra": "".join(
                _yaml({key: value})
                for key, value in (
                    ("extra", extra.extra),
                    ("extra_css", extra.extra_css),
                    ("extra_javascript", extra.extra_javascript),
                )
                if value
            ),
        },
    )
    nav = (
        build_nav(root / "docs", packages, work=config.docs.work)
        if (root / "docs" / "_areas.yml").is_file()
        else ""
    )
    return DerivedArtifact(
        "mkdocs.yml", ArtifactKind.MANAGED, NAV_BLOCK.render(text, nav)
    )


def _yaml(value: Mapping[str, Any] | Sequence[Any] | None) -> str:
    """*value* as block YAML, or `""` when it is empty."""
    return YamlUtils.serialize(value, width=sys.maxsize) if value else ""


def _indent(text: str) -> str:
    return "".join(f"  {line}\n" for line in text.splitlines())


def _in_work_model(config: KilnConfig, root: Path, path: str) -> bool:
    """Whether *path* is rendered under the repository's `[docs] work`.

    With it off, only a work-item `_structure.md` that already exists stays.
    """
    if config.docs.work or not path.startswith(_WORK_SEEDS):
        return True
    return path.endswith("/_structure.md") and (root / path).is_file()


def _kind(path: str, work: bool) -> ArtifactKind:
    if not work and path.startswith(_WORK_SEEDS):
        return ArtifactKind.SEEDED
    managed = path.endswith("/_structure.md") or path == _RELEASING
    return ArtifactKind.MANAGED if managed else ArtifactKind.SEEDED
