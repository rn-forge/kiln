"""The artifacts `tasks` renders: `Taskfile.yml`, `tasks/*.yml`, and includes."""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any, cast

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import Artifact, ArtifactKind
from rn_forge.commons.generation.templated import TemplateArtifact, render_artifacts
from rn_forge.commons.text.templates import TemplateEngine

from rn_forge.kiln.archetypes import KILN_REF, kiln_command
from rn_forge.kiln.config import (
    KilnConfig,
    api_module,
    api_package,
    api_settings,
    backend_row,
    internal_packages,
    members,
    package_module,
    release_group,
    web_project,
    web_settings,
)
from rn_forge.kiln.constants import DOCS_VERBS, KILN_GIT
from rn_forge.kiln.modules.core.coverage import reuses_coverage, reuses_node_coverage
from rn_forge.kiln.modules.core.pins import load_pins
from rn_forge.kiln.modules.tasks.verbs import root_tasks

__all__ = ["OVERRIDABLE", "render"]

_KNOWN_NAMESPACES = ("workspace", "quality", "python", "ci")
OVERRIDABLE = (
    "workspace:clean",
    "python:clean",
    "node:clean",
    "docs:clean",
    "quality:lint:markdown",
    "quality:lint:toml",
    "quality:lint:yaml",
    "quality:format:markdown",
    "quality:format:toml",
    "quality:format:yaml",
    "python:install",
    "python:lint",
    "python:lint:imports",
    "python:format",
    "python:typecheck",
    "python:test",
    "python:test:coverage",
    "python:build",
    "python:version",
    "ci:lint:workflows",
    "api:dev",
    "web:dev",
    *DOCS_VERBS,
    "node:install",
    "node:lint",
    "node:test",
    "node:build",
    "node:typecheck",
    "node:e2e",
    "node:format",
    "node:lint:format",
)
_GITLEAKS_PLATFORMS = (
    ("Linux-x86_64", "linux_x64"),
    ("Darwin-arm64", "darwin_arm64"),
)
# Dual-licensed Artistic or GPL, taken under Artistic; reached through the
# rendered docs group (mkdocs-monorepo-plugin -> python-slugify).
_LICENSES_ALWAYS_IGNORED = ("text-unidecode",)


def _validate_overrides(config: KilnConfig, known: set[str]) -> None:
    for key in config.tasks.command_overrides:
        if key not in known:
            raise AppException(
                "tasks.command_overrides.{}: unknown task — this archetype renders {}",
                key,
                ", ".join(sorted(known)),
            )


def _kiln_commands(config: KilnConfig) -> tuple[str, str]:
    """The `kiln` and `kiln-devops` command lines the Taskfiles call."""
    if package_module(config) == "rn_forge.kiln":
        return "uv run kiln", "uv run kiln-devops"
    pin = config.kiln_pin
    ref = pin.ref if pin is not None else KILN_REF
    return kiln_command(ref), kiln_command(ref, "kiln-devops")


def _backend_keys(config: KilnConfig) -> dict[str, object]:
    api = api_settings(config)
    row = backend_row(config)
    return {
        "backend": api.backend if api else None,
        "backend_client": row is not None and row.client,
        "backend_manage_py": row is not None and row.manage_py,
    }


def _port_keys(config: KilnConfig) -> dict[str, object]:
    api = api_settings(config)
    web_ui = web_settings(config)
    return {
        "docs_port": config.docs.port,
        "api_port": api.api_port if api else None,
        "web_port": web_ui.web_port if web_ui else None,
    }


def _gitleaks() -> list[dict[str, str]]:
    pins = cast("dict[str, Any]", load_pins()["gitleaks"])
    return [
        {
            "uname": uname,
            "url": pins[platform]["url"],
            "sha256": pins[platform]["sha256"],
        }
        for uname, platform in _GITLEAKS_PLATFORMS
    ]


def _entrypoint_comment(config: KilnConfig) -> list[str]:
    tools = [f"`{tool}`" for tool in config.manifest.forbidden_tools]
    listed = f"{', '.join(tools[:-1])} or {tools[-1]}"
    sentence = (
        f"The only entrypoint. Nobody — human, agent or CI — invokes {listed} "
        "directly; `kiln doctor`'s `ci-entrypoint` check enforces that for every "
        "workflow file."
    )
    return [f"# {line}" for line in textwrap.wrap(sentence, width=78)]


def _context(config: KilnConfig, *, node: bool) -> dict[str, object]:
    manifest = config.manifest
    packages = [Path(package).name for package in members(config)]
    api_name = api_package(config)
    api = api_settings(config)
    web_ui = web_settings(config)
    tasks_config = config.tasks
    ci = config.ci
    policy = ci.licenses_policy()
    kiln, devops = _kiln_commands(config)
    context: dict[str, object] = {
        "devops": devops,
        "kiln": kiln,
        "kiln_git": KILN_GIT,
        "kiln_own": package_module(config) == "rn_forge.kiln",
        "name": config.name,
        "package": package_module(config),
        "workspace": manifest.layout == "workspace",
        "variant": manifest.layout
        if manifest.layout in ("workspace", "web")
        else "default",
        "entrypoint_comment": _entrypoint_comment(config),
        "packages": packages,
        "internal_packages": internal_packages(config),
        "package_dirs": list(members(config)),
        "release": config.release,
        "npm_publish": config.release == "npm",
        "site_dir": config.docs_site_dir,
        "includes": tasks_config.includes,
        "extra_refs": tasks_config.extra_refs,
        "overrides": tasks_config.command_overrides,
        "checks": config.ci_checks,
        "gitleaks": _gitleaks(),
        "licenses_deny": policy.deny,
        "licenses_ignore": [
            *policy.ignore,
            *sorted({config.name, *packages, *([api_name] if api_name else [])}),
            *_LICENSES_ALWAYS_IGNORED,
        ],
        "licenses_ignore_node": list(policy.ignore),
        "audit_ignore": [entry.id for entry in ci.audit_policy().ignore],
        "sonar": ci.sonar,
        "coverage_reuse": reuses_coverage(config),
        "node_coverage_reuse": reuses_node_coverage(config),
        "web": manifest.layout == "web",
        "web_app": manifest.frontend,
        "node": node,
        "node_lib": manifest.layout == "node",
        "docs_site": manifest.layout == "docs",
        "release_group": release_group(config),
        **_backend_keys(config),
        "api_dir": api.api_dir if api else None,
        "api_package": api_name,
        "api_module": api_module(config),
        **_port_keys(config),
        "web_dir": web_ui.web_dir if web_ui else None,
        "web_project": web_project(config),
    }
    context["root_tasks"] = root_tasks(context)
    return context


def render(config: KilnConfig) -> list[Artifact]:
    """Render `Taskfile.yml`, `tasks/*.yml`, and one seeded file per include."""
    manifest = config.manifest
    web = manifest.layout == "web"
    web_app = manifest.frontend
    node = web_app or manifest.layout == "node"
    tasks_config = config.tasks
    ci = config.ci
    known = {
        name
        for name in OVERRIDABLE
        if name.split(":", 1)[0] in _KNOWN_NAMESPACES
        or name.startswith("docs:")
        or (web and name.startswith("api:"))
        or (web_app and name.startswith("web:"))
        or (node and name.startswith("node:"))
    }
    _validate_overrides(config, known)
    context = _context(config, node=node)
    engine = TemplateEngine.cached(
        package="rn_forge.kiln.modules.tasks",
        variable_start_string="[[",
        variable_end_string="]]",
    )
    return render_artifacts(
        engine,
        context,
        [
            TemplateArtifact("Taskfile.yml"),
            TemplateArtifact("tasks/workspace.yml"),
            TemplateArtifact("tasks/quality.yml"),
            TemplateArtifact("tasks/python.yml"),
            TemplateArtifact("tasks/kiln.yml"),
            TemplateArtifact("tasks/docs.yml"),
            TemplateArtifact("tasks/deps.yml"),
            TemplateArtifact("tasks/api.yml", enabled=web),
            TemplateArtifact("tasks/web.yml", enabled=web_app),
            TemplateArtifact("tasks/node.yml", enabled=node),
            TemplateArtifact("tasks/ci.yml"),
            TemplateArtifact("tasks/sonar.yml", enabled=ci.sonar),
            TemplateArtifact(
                "tasks/release.yml", enabled="release-evidence" in config.ci_checks
            ),
            *(
                TemplateArtifact(
                    include.taskfile,
                    ArtifactKind.SEEDED,
                    template="tasks/include.yml.j2",
                )
                for include in tasks_config.includes
            ),
        ],
    )
