"""The node module's parts of the [archetype] table."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from rn_forge.kiln.modules.core.config.schema import ArchetypeSettings

__all__ = ["NodeLibSettings", "NodeReleasePart", "WebPart"]


class WebPart(ArchetypeSettings):
    """The frontend workspace's selectors."""

    frontend: Literal["angular", "react", "svelte"] = "angular"
    """The frontend framework. Changing it re-renders the frontend member's
    files and tasks on `kiln apply`."""
    web_dir: str = "apps/web"
    """The frontend member's directory. Changing it moves where `kiln apply`
    renders the member's files; it does not move existing code."""
    web_port: int = Field(default=4200, ge=1, le=65535)
    """The port the frontend dev server listens on. Changing it rewrites
    `web:dev` on `kiln apply`."""


class NodeReleasePart(ArchetypeSettings):
    """How a node archetype's projects release."""

    release_group: Literal["fixed", "independent"] = "fixed"
    """How the publishable projects release. `fixed` releases them together
    under one `v<version>` tag; `independent` versions, tags and releases each
    project on its own, as `<project>-v<version>`. `kiln new` seeds `nx.json`
    for it; changing it later re-renders the tasks, CI and standard on
    `kiln apply`, and `nx.json`, which the repository owns, is edited by
    hand."""


class NodeLibSettings(NodeReleasePart):
    """The `node-lib` archetype's settings."""
