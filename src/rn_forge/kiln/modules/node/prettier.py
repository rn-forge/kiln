"""The Prettier configuration `node-lib` and `python-web-app` render."""

from __future__ import annotations

from rn_forge.commons.fs.blocks import ManagedBlock
from rn_forge.commons.generation import Artifact, ArtifactKind
from rn_forge.commons.generation.templated import TemplateArtifact, render_artifacts
from rn_forge.commons.text.templates import TemplateEngine

from rn_forge.kiln import __version__
from rn_forge.kiln.config import KilnConfig, api_settings, web_settings
from rn_forge.kiln.constants import ArchetypeName

__all__ = ["PRETTIERIGNORE_BLOCK", "render"]

PRETTIERIGNORE_BLOCK = ManagedBlock("rn-forge kiln")
"""kiln's fenced block in the repo's `.prettierignore`."""


def render(config: KilnConfig) -> list[Artifact]:
    """Render `.prettierrc`, the `.prettierignore` block and the generator config.

    Returns:
        The two artifacts for `node-lib` and `python-web-app`, plus the seeded
        `openapi-ts.config.ts` for a FastAPI `python-web-app`; `[]` otherwise.
    """
    if config.archetype not in {ArchetypeName.NODE_LIB, ArchetypeName.PYTHON_WEB_APP}:
        return []
    engine = TemplateEngine.cached(package="rn_forge.kiln.modules.node")
    api = api_settings(config)
    web_ui = web_settings(config)
    client = config.is_web_app and api is not None and api.backend == "fastapi"
    context = {
        "client": client,
        "web_dir": web_ui.web_dir if web_ui else None,
        "kiln_version": __version__,
        "docs": config.docs_profile == "mkdocs",
        "site_dir": config.docs_site_dir,
    }
    return render_artifacts(
        engine,
        context,
        [
            TemplateArtifact(".prettierrc", template="prettierrc.j2"),
            TemplateArtifact(
                ".prettierignore",
                ArtifactKind.BLOCK,
                template="prettierignore.j2",
                block=PRETTIERIGNORE_BLOCK,
            ),
            TemplateArtifact(
                "openapi-ts.config.ts",
                ArtifactKind.SEEDED,
                template="openapi-ts.config.ts.j2",
                enabled=client,
            ),
        ],
    )
