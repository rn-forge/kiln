"""The root of the `config.toml` schema.

The root is `schema_version`, `[repository]` and the `[cli]` and
`[lifecycle]` tables rn-forge-cli and rn-forge-tooling read.
`rn_forge.kiln.config.ConfigDocument` adds every module's section.
"""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import ConfigDict, model_validator
from rn_forge.commons.lang.models import StrictModel

from rn_forge.kiln.modules.core import kiln_ref

__all__ = [
    "SCHEMA_VERSION",
    "ArchetypeSettings",
    "ConfigModel",
    "KilnPin",
    "RepositoryConfig",
    "RootConfig",
]

SCHEMA_VERSION = 1
"""The config schema this kiln understands."""


class ConfigModel(StrictModel):
    """A strict config model whose attribute docstrings become field descriptions."""

    model_config: ClassVar[ConfigDict] = {
        **StrictModel.model_config,
        "use_attribute_docstrings": True,
    }


class ArchetypeSettings(ConfigModel):
    """An archetype's [archetype] table; an archetype with no settings takes it empty."""


class RepositoryConfig(ConfigModel):
    """What the repository asserts about itself."""

    name: str
    """The repository's name. It names the package and the project and is
    written into generated files. Changing it re-renders them on `kiln apply`:
    generated files follow the name, and seeded files keep the name they were
    created with (the root `pyproject.toml`'s `[project].name`,
    `<name>.code-workspace`)."""
    owner: str
    """The GitHub owner (user or organisation) that holds the repository. It
    forms the absolute URLs kiln writes: each package's `[project.urls]` and
    the docs site's `site_url` and `repo_url`. There is no default. `kiln new`
    takes it from `--owner`."""
    archetype: str
    """The repository's shape, which sets its modules, files and dependencies.
    Changing it re-renders most generated files, and `kiln apply` does not
    migrate the code itself."""
    description: str | None = None
    """One sentence on what the repository is, written as `mkdocs.yml`'s
    `site_description`. Changing it rewrites `mkdocs.yml` on `kiln apply`.
    Default: the description kiln renders."""


class KilnPin(ConfigModel):
    """The kiln this repository runs."""

    ref: str
    """The kiln this repository runs: a full 40-character commit SHA, which
    `kiln upgrade` writes for a branch or a tag. A release tag, `v<version>`, is
    also accepted. `kiln apply` pins the dev dependency, the `uvx` commands and
    the CI install to it. A branch name is refused."""
    track: str | None = None
    """The branch or release tag `ref`'s commit was taken from, which
    `kiln upgrade` follows when given no ref. Only with a SHA `ref`. Default:
    none."""

    @model_validator(mode="after")
    def _ref_is_a_commit(self) -> KilnPin:
        if not (kiln_ref.TAG.match(self.ref) or kiln_ref.SHA.match(self.ref)):
            raise ValueError(
                f"kiln.ref: {self.ref!r} names a branch; run "
                f"`task kiln:pin -- {self.ref}` to pin its newest commit"
            )
        if self.track is not None and not kiln_ref.SHA.match(self.ref):
            raise ValueError("kiln.track: needs a commit SHA in kiln.ref")
        return self


class RootConfig(ConfigModel):
    """The sections every kiln config has, whatever its modules."""

    schema_version: int
    """The config schema this file was written for. `kiln upgrade`
    raises it; do not edit it by hand."""
    repository: RepositoryConfig
    kiln: KilnPin | None = None
    """The kiln this repository pins. Absent until the first kiln release."""
    cli: dict[str, Any] | None = None
    """The command line this repository exposes, read by rn-forge-cli's
    `CliApp.from_config` and carried as written. `kiln apply` does not read it."""
    lifecycle: dict[str, Any] | None = None
    """The lifecycle verbs mounted under the CLI, read by rn-forge-tooling's
    `build_tool_app` and carried as written. `kiln apply` does not read it."""
