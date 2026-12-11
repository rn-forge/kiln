"""The `[tasks]` config section."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import Field, field_validator, model_validator

from rn_forge.kiln.modules.core.config.schema import ConfigModel

if TYPE_CHECKING:
    from rn_forge.kiln.config import KilnConfig

__all__ = [
    "GENERATED_NAMESPACES",
    "ROOT_VERBS",
    "WEB_APP_VERBS",
    "TaskInclude",
    "TasksConfig",
    "root_verbs",
]

ROOT_VERBS = (
    "setup",
    "validate",
    "lint",
    "format",
    "typecheck",
    "test",
    "test:coverage",
    "build",
    "version",
    "clean",
)
"""The root Taskfile's fixed vocabulary."""

WEB_APP_VERBS = ("dev",)
"""The root verbs a `python-web-app` adds: `dev` serves the API and the frontend
together. They wrap a dev server, so `tasks.extra_refs` cannot extend them."""

DOCS_SITE_VERBS = ("setup", "validate", "lint", "format", "build", "clean")
"""The root verbs a `docs-site` renders: the rest have no code to act on."""


def root_verbs(config: KilnConfig) -> tuple[str, ...]:
    """The root verbs *config*'s archetype renders and requires."""
    if config.is_docs_site:
        return DOCS_SITE_VERBS
    return ROOT_VERBS + (WEB_APP_VERBS if config.is_web_app else ())


GENERATED_NAMESPACES = frozenset(
    {
        "quality",
        "python",
        "kiln",
        "docs",
        "workspace",
        "ci",
        "sonar",
        "release",
        "api",
        "web",
        "node",
    }
)
"""The namespaces the generated `Taskfile.yml` includes, which a repo include
cannot take."""


class TaskInclude(ConfigModel):
    """A repo-owned taskfile the generated `Taskfile.yml` includes."""

    namespace: str
    """The namespace its tasks are called under (`task <namespace>:<task>`).
    Changing it rewrites the include in `Taskfile.yml` on `kiln apply`."""
    taskfile: str
    """The taskfile's path, relative to the repository root. Changing it
    rewrites the include in `Taskfile.yml` on `kiln apply`."""

    @field_validator("namespace")
    @classmethod
    def _not_generated(cls, value: str) -> str:
        if value in GENERATED_NAMESPACES:
            raise ValueError(
                f"tasks.includes namespace {value!r} is a namespace kiln generates"
            )
        return value


class TasksConfig(ConfigModel):
    """What the repo adds to the generated task surface."""

    includes: list[TaskInclude] = Field(default_factory=list[TaskInclude])
    """Repo-owned taskfiles the generated `Taskfile.yml` includes. Changing
    the list rewrites `Taskfile.yml` on `kiln apply`."""
    extra_refs: dict[str, list[str]] = Field(default_factory=dict)
    """Extra tasks a root verb calls, keyed by that verb (`validate`, `test`, ...).
    Changing it rewrites the root verb in `Taskfile.yml` on `kiln apply`."""
    command_overrides: dict[str, str] = Field(default_factory=dict)
    """A replacement command for an inner task, keyed by the task's name.
    Changing it rewrites that task in `tasks/*.yml` on `kiln apply`."""

    @model_validator(mode="before")
    @classmethod
    def _audit_moved(cls, data: Any) -> Any:
        if "audit" in (data or {}):
            raise ValueError("tasks.audit moved to [ci.checks] pip-audit")
        return data

    @field_validator("extra_refs")
    @classmethod
    def _keys_are_root_verbs(cls, value: dict[str, list[str]]) -> dict[str, list[str]]:
        for key in value:
            if key not in ROOT_VERBS:
                raise ValueError(
                    f"tasks.extra_refs.{key} is not one of the ten root verbs "
                    f"({', '.join(ROOT_VERBS)})"
                )
        return value

    @model_validator(mode="after")
    def _targets_name_a_namespace(self) -> TasksConfig:
        known = GENERATED_NAMESPACES | {i.namespace for i in self.includes}
        verbs = {*ROOT_VERBS, *WEB_APP_VERBS}
        for verb, targets in self.extra_refs.items():
            for target in targets:
                name = target.removeprefix(":")
                namespace, sep, _ = name.partition(":")
                if name in verbs or (sep and namespace in known):
                    continue
                raise ValueError(
                    f"tasks.extra_refs.{verb} target {target!r} names no namespace "
                    f"kiln generates or tasks.includes declares"
                )
        return self
