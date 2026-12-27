"""`kiln generate`: its `package` and `docs` generators."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from rn_forge.cli import Argument, CliApp, CliOptions
from rn_forge.commons.runtime.console import console

from rn_forge.kiln.commands import output
from rn_forge.kiln.commands.packages import add_package
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.config import api_settings, docs_members
from rn_forge.kiln.constants import CONFIG_PATH
from rn_forge.kiln.modules.core import umbrella
from rn_forge.kiln.modules.core.checks import pin
from rn_forge.kiln.modules.docs import generate as docs_generator

__all__ = ["docs_generate", "generate_app", "generate_package"]


def generate_package(
    name: str,
    path: Path = Path(),
    json: bool = False,
    module: str | None = None,
) -> None:
    """Add the package NAME to a Python repository at --path: python-lib, python-app, python-tool, python-web-api or python-web-app.

    Writes the package, its docs site, changelog and README, and updates the
    config, the workspace and the managed files that list packages. Everything
    is checked before anything is written. `--module` sets a dotted import
    module (a namespace package such as `rn_forge.cli`) in place of the one
    derived from NAME. In an application repository (python-app, python-tool,
    python-web-api, python-web-app) the package is internal, with no docs site,
    changelog, README or URLs, and the root package, or for a web archetype the
    API, depends on it.

    Raises:
        AppException: The archetype is not `python-lib`, `python-app`,
            `python-tool`, `python-web-api` or `python-web-app`
            (`generate.unsupported-archetype`), NAME is not a kebab-case
            distribution name (`generate.invalid-name`), `--module` is not a
            dotted import module (`generate.invalid-module`), NAME is already a
            package or `packages/NAME` exists (`generate.package-exists`), the
            config's `[kiln] ref` pins a kiln other than the running one, or a
            step or the apply fails.
    """
    CliOptions.current(json_output=json).apply()
    root = umbrella.find_root(path.resolve())
    pin.refuse_other_kiln(ConfigManager().load(root), root)
    result = add_package(root, name, module)
    relative = f"packages/{name}"
    api = api_settings(ConfigManager().load(root))
    api_files = [f"{api.api_dir}/pyproject.toml"] if api is not None else []

    written = sorted(
        file.relative_to(root).as_posix()
        for file in (root / relative).rglob("*")
        if file.is_file() and "__pycache__" not in file.parts
    )
    rows = output.change_rows(result.changes)
    output.emit_rows(
        {
            "root": str(root),
            "written": [CONFIG_PATH.as_posix(), "pyproject.toml", *api_files, *written],
            "artifacts": rows,
        },
        rows,
    )


def docs_generate(
    path: Annotated[Path, Argument(help="The repository root.")] = Path(),
) -> None:
    """Regenerate the derived regions of PATH's docs, such as `mkdocs.yml`'s nav.

    `kiln doctor` checks that they are current.
    """
    config = ConfigManager().load(path)
    packages = docs_members(config)
    written, findings = docs_generator.generate(
        path,
        packages,
        ci_matrix=config.ci_matrix(every_archetype=True),
        work=config.docs.work,
    )
    if not written:
        console.info("no change")
    for file in written:
        console.success("updated {}", file)
    output.report_findings(findings, path, "finding(s) in")


generate_app = CliApp("kiln", "Generate parts of a repository.")
"""The `generate` namespace; each generator is a command on it."""
generate_app.command(name="package")(generate_package)
generate_app.command(name="docs")(docs_generate)
