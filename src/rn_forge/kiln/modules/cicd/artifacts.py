"""The artifacts `cicd` renders: the workflows, the setup action, Sonar's properties and `node-lib`'s Nx Cloud agents."""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import JsonUtils
from rn_forge.commons.generation import Artifact, ArtifactKind
from rn_forge.commons.generation.templated import TemplateArtifact, render_artifacts
from rn_forge.commons.text.templates import TemplateEngine

from rn_forge.kiln.config import (
    KilnConfig,
    api_settings,
    backend_row,
    internal_packages,
    members,
    release_group,
    web_project,
    web_settings,
)
from rn_forge.kiln.constants import UMBRELLA
from rn_forge.kiln.modules.cicd import controls, registry
from rn_forge.kiln.modules.cicd.config import STAGES
from rn_forge.kiln.modules.core.coverage import reuses_coverage, reuses_node_coverage
from rn_forge.kiln.modules.core.pins import load_pins
from rn_forge.kiln.modules.core.versions import PYTHON_VERSION

__all__ = ["load_pins", "render"]

_PACKAGE = "rn_forge.kiln.modules.cicd"

_NX_CLOUD_IMAGE = "ubuntu22.04-node24.14-v1"

# The scaffold's `--name`. Angular writes coverage under it, and moving the app
# to another `web_dir` does not rename the project.

_NODE_LIB_EXCLUSIONS = (
    "**/node_modules/**",
    "**/dist/**",
    "**/*.stories.ts",
    "**/.storybook/**",
    "**/.venv/**",
)
_WEB_APP_EXCLUSIONS = ("**/node_modules/**", "**/dist/**", "**/*.spec.ts")

STAGE_VARIANTS: dict[str, dict[str, str]] = {
    "smoke": {"node": "node"},
    "sonar": {"node": "node"},
    "release": {"node": "node"},
    "verify-release": {"node": "node", "python-workspace": "workspace"},
    "docs": {"node": "node", "python-workspace": "workspace"},
}
"""Each stage template's variant per CI family; a family not listed takes `default`."""

_FAMILIES = {
    "docs": "docs",
    "node": "node",
    "workspace": "python-workspace",
    "single": "python",
    "web": "python",
}

_PLAN_KEYS = (
    "release-order",
    "packages",
    "integration",
    "smoke",
    "suites",
    "pytest-args",
    "docs",
)


def pinned_actions() -> list[str]:
    """The `uses` of every pinned action, sorted, which is Dependabot's
    `dependency-name` for it, sub-path actions included."""
    return sorted({table["uses"] for table in load_pins().values() if "uses" in table})


def _check_jobs(checks: frozenset[str]) -> list[str]:
    return [
        check.job
        for check in registry.CHECKS
        if check.gates and check.job and check.name in checks
    ]


def generated_checks(config: KilnConfig, checks: frozenset[str]) -> list[str]:
    """The jobs kiln generates that run before a release, by job id."""
    layout = config.manifest.layout
    node_lib = layout == "node"
    docs_site = layout == "docs"
    before = ["validate", "dependency-review"]
    if node_lib:
        before += ["test-cloud", "test-local", "smoke"]
    if not node_lib and not docs_site:
        before += ["plan", "test"]
        if config.manifest.frontend:
            before.append("test-frontend")
        before += ["integration", "smoke", "suites"]
    if config.ci.sonar:
        before.append("sonar")
    before += _check_jobs(checks)
    return before


def job_needs(config: KilnConfig, checks: frozenset[str]) -> dict[str, list[str]]:
    """The `needs` list of each `ci.yml` job whose list depends on config, by job id."""
    layout = config.manifest.layout
    release = config.release
    before = generated_checks(config, checks)
    before += [job.name for job in config.ci.jobs if job.required]
    staged = ["release", "verify-release"] if release != "none" else []
    after = list(staged)
    if "umbrella-release" in checks:
        after.append("umbrella")
    if "release-evidence" in checks:
        after.append("evidence")
    needs = {"checks-ok": before}
    after.append("docs")
    needs["docs"] = [
        "checks-ok",
        *(["plan"] if layout == "workspace" else []),
        *staged,
    ]
    needs["ci-ok"] = ["checks-ok", *after]
    return needs


def _stage_template(stage: str, family: str) -> str:
    if stage == "integration":
        return "workflows/_integration.yml.j2"
    variant = STAGE_VARIANTS.get(stage, {}).get(family, "default")
    return f"workflows/{stage}/{variant}.yml.j2"


def render(config: KilnConfig) -> list[Artifact]:
    """Render the setup action, `ci.yml` and its reusable stage workflows `_<stage>.yml`, `dependabot.yml`, `scorecard.yml` (when `ci.checks.scorecard` is on), `sonar-project.properties` and, for `node-lib`, `.nx/workflows/agents.yaml`.

    Raises:
        AppException: a `ci.checks` entry needs a `[ci] release` other than `none`.
        ValueError: `ci.release` does not fit the archetype, or a `ci.jobs` job is `scoped` on `docs-site`.
    """
    manifest = config.manifest
    ci = config.ci
    release = config.release
    if config.manifest.layout == "docs":
        for job in ci.jobs:
            if job.scoped:
                raise ValueError(
                    f"ci.jobs '{job.name}' scoped = true is not available for docs-site"
                )
    checks = registry.enabled_names(ci, config.archetype, len(members(config)))
    if "umbrella-release" in checks and ci.release == "none":
        raise AppException(
            "cicd.render: ci.checks.umbrella-release needs [ci] release other than none"
        )
    if "release-evidence" in checks and ci.release == "none":
        raise AppException(
            "cicd.render: ci.checks.release-evidence needs [ci] release other than none"
        )
    if not config.docs.work:
        for name in ("umbrella-release", "release-evidence"):
            if name in checks:
                raise AppException("cicd.render: ci.checks.{} needs [docs] work", name)
    workspace = manifest.layout == "workspace"
    family = _FAMILIES[manifest.layout]
    web = manifest.layout == "web"
    web_app = manifest.frontend
    node_lib = manifest.layout == "node"
    docs_site = manifest.layout == "docs"
    api = api_settings(config)
    backend = backend_row(config)
    web_ui = web_settings(config)
    context: dict[str, object] = {
        "forbidden_tools": "/".join(config.manifest.forbidden_tools),
        "name": config.name,
        "workspace": workspace,
        "packages": [Path(package).name for package in members(config)],
        "internal_packages": internal_packages(config),
        "python_version": PYTHON_VERSION,
        "site_dir": config.docs_site_dir,
        "sonar": ci.sonar,
        "sonar_exclusions": [
            *(_NODE_LIB_EXCLUSIONS if node_lib else ()),
            *(_WEB_APP_EXCLUSIONS if web_app else ()),
            *(
                (f"{web_ui.web_dir}/src/app/api/**",)
                if web_app
                and backend is not None
                and web_ui is not None
                and backend.client
                else ()
            ),
            *ci.sonar_exclusions,
        ],
        "sonar_coverage_exclusions": list(ci.sonar_coverage_exclusions),
        "release": release,
        "npm_publish": release == "npm",
        "doctor_full": ci.doctor_full,
        "checks": checks,
        "coverage_reuse": reuses_coverage(config),
        "node_coverage_reuse": reuses_node_coverage(config),
        "plan_keys": _PLAN_KEYS,
        "pins": load_pins(),
        "pinned_actions": pinned_actions(),
        "organization": config.owner,
        "web": web,
        "web_app": web_app,
        "node_test_overridden": bool(config.tasks.command_overrides.get("node:test")),
        "node_lib": node_lib,
        "docs_site": docs_site,
        "release_group": release_group(config),
        "node": web_app or node_lib,
        "nx_cloud_image": _NX_CLOUD_IMAGE,
        "hooks": ci.hooks,
        "jobs": ci.jobs,
        "required_jobs": [job.name for job in ci.jobs if job.required],
        "check_jobs": _check_jobs(checks),
        "family": family,
        "needs": job_needs(config, checks),
        "generated_checks": generated_checks(config, checks),
        "api_dir": api.api_dir if api else None,
        "web_dir": web_ui.web_dir if web_ui else None,
        "web_project": web_project(config),
    }
    # GitHub's own `${{ }}` expressions fill these templates, so Jinja's variables use `[[ ]]`.
    engine = TemplateEngine.cached(
        package=_PACKAGE, variable_start_string="[[", variable_end_string="]]"
    )
    # A library workspace's `release` job is inline in `ci.yml`: PyPI matches the
    # trusted publisher on the callee of a reusable workflow and the attestation on the caller.
    stages = {
        "integration": not (node_lib or docs_site),
        "smoke": not docs_site,
        "sonar": ci.sonar,
        "release": release != "none" and not workspace,
        "verify-release": release != "none",
        "docs": True,
    }
    rows = [
        (".github/actions/setup/action.yml", "action.yml.j2", True),
        (".github/workflows/ci.yml", "ci.yml.j2", True),
        *(
            (
                f".github/workflows/_{stage}.yml",
                _stage_template(stage, family),
                stages[stage],
            )
            for stage in STAGES
        ),
        (".github/dependabot.yml", "dependabot.yml.j2", True),
        (
            ".github/workflows/scorecard.yml",
            "scorecard.yml.j2",
            "scorecard" in checks,
        ),
        (".nx/workflows/agents.yaml", "agents.yaml.j2", node_lib),
        ("sonar-project.properties", "sonar-project.properties.j2", ci.sonar),
    ]
    artifacts = render_artifacts(
        engine,
        context,
        [
            TemplateArtifact(path, template=template, enabled=enabled)
            for path, template, enabled in rows
        ],
    )
    if "release-evidence" in checks:
        text = JsonUtils.serialize(
            controls.manifest(checks, release, config.archetype),
            indent=2,
            ensure_ascii=False,
        )
        artifacts.append(
            Artifact(
                (UMBRELLA / "security-controls.json").as_posix(),
                ArtifactKind.MANAGED,
                text + "\n",
            )
        )
    return artifacts
