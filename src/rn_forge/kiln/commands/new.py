"""`kiln new`: create a repository from an archetype."""

from __future__ import annotations

import shutil
from pathlib import Path

from rn_forge.cli import CliOptions
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils
from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.runtime.console import console

from rn_forge.kiln import archetypes
from rn_forge.kiln.commands import ask, output
from rn_forge.kiln.commands.packages import add_package
from rn_forge.kiln.composition import catalog, cycle, tooling
from rn_forge.kiln.composition.manager import ConfigManager, read_start
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.composition.registry import builtin
from rn_forge.kiln.config import KilnConfig, docs_members, internal_packages
from rn_forge.kiln.migrations import runner
from rn_forge.kiln.modules.core import kiln_ref
from rn_forge.kiln.modules.core.names import module_name
from rn_forge.kiln.modules.core.process import run
from rn_forge.kiln.modules.docs import generate as docs_generator
from rn_forge.kiln.modules.docs.scaffold import scaffold_adr_index
from rn_forge.kiln.modules.instructions import scaffold as instructions_scaffold
from rn_forge.kiln.modules.node import scaffold as node_scaffold
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.modules.python import scaffold as python_scaffold
from rn_forge.kiln.modules.python import starter as python_starter
from rn_forge.kiln.utils import printing

__all__ = ["FLAG_NAMES", "STAGING", "flag_layer", "new", "resolve_config"]


def new(
    directory: Path,
    archetype: str = "",
    backend: str | None = None,
    frontend: str | None = None,
    module: str | None = None,
    config: str | None = None,
    owner: str | None = None,
    allow_untested: bool = False,
    dry_run: bool = False,
    yes: bool = False,
    json: bool = False,
) -> None:
    """Create a repository at DIRECTORY, previewing unless `--yes` is given.

    The repository's name is `--config`'s `[repository] name`, else the
    directory's. Its GitHub owner is `--owner`, else `--config`'s
    `[repository] owner`; there is no default (`new.owner-required`).
    `--config` takes a local `config.toml`.

    On a terminal, without `--yes` or `--json`, each value no flag and no
    `--config` gave is asked for: the archetype, the owner, the backend and
    frontend and the import module where the archetype has them. The
    archetype, backend and frontend are arrow-key
    menus. After the preview it prints a table of what it will create and asks
    to create the repository; `--dry-run` never asks that.

    Without `--yes`, prints the resolved config and the artifacts it would
    produce, and writes nothing. With `--yes`, writes `config.toml`, scaffolds
    the tree and applies it. A `python-lib` config's `packages`
    are then generated in order, as `kiln generate package` would; if any
    fails, DIRECTORY is not created.

    `--backend` and `--frontend` are omitted (left `None`) unless given, so a
    config-selected value or the archetype's own default survives; passing
    either for an archetype that does not declare it is refused, naming the
    key. `--module` sets the dotted import module of a `python-app` or
    `python-tool` repository (a namespace package such as `rn_forge.agentkit`)
    in place of the one derived from the name.

    Raises:
        AppException: `--archetype` is missing or unknown, no owner is given
            (`new.owner-required`), the archetype or a flag value is untested
            and `--allow-untested` is not given, DIRECTORY is non-empty, or the
            config, scaffold, apply or check step fails, including a
            `generate.*` error from one of a `python-lib` config's packages.
    """
    CliOptions.current(json_output=json).apply()
    asking = ask.interactive(yes=yes, json=json)
    if asking:
        filled = ask.fill(
            directory,
            archetype=archetype,
            owner=owner,
            backend=backend,
            frontend=frontend,
            module=module,
            config=config,
            allow_untested=allow_untested,
        )
        archetype, owner = filled.archetype, filled.owner
        backend, frontend, module = filled.backend, filled.frontend, filled.module
    if not archetype:
        raise AppException("--archetype is required")

    resolved = resolve_config(
        directory.name,
        archetype=archetype,
        backend=backend,
        frontend=frontend,
        module=module,
        config=config,
        owner=owner,
        allow_untested=allow_untested,
    )
    internal = (
        [p["dir"] for p in internal_packages(resolved)]
        if resolved.manifest.layout in ("web", "single")
        else []
    )
    members = [*docs_members(resolved), *internal]
    declared = python_scaffold.declared_modules(resolved)
    bare = python_scaffold.without_members(resolved)

    if not yes or dry_run:
        prepared = cycle.prepare(directory, config=resolved, starters="")
        rows = output.change_rows(prepared.plan.changes)
        _report(directory, resolved, rows)
        if dry_run or not asking:
            return
        _summary(
            directory,
            [
                ("Archetype", archetype),
                ("Owner", owner),
                ("Backend", backend),
                ("Frontend", frontend),
                ("Module", module),
            ],
        )
        if not printing.confirm("Create {}?", directory, default=False):
            return

    if directory.exists() and any(directory.iterdir()):
        raise AppException("{} is not empty", directory)

    workspace = _stage(directory.name)
    catalog.write(workspace, bare)
    if resolved.manifest.python_product:
        raw_backend = workspace.parent / "backend"
        python_scaffold.scaffold_backend(raw_backend, bare)
        python_scaffold.reconcile_backend(
            raw_backend, workspace, bare, tooling.root_groups(bare)
        )
    else:
        tooling.write_root(workspace, bare)
    frontend_workspace = node_scaffold.scaffold_node(
        workspace.parent / "frontend", bare
    )
    if frontend_workspace is not None:
        node_scaffold.reconcile_node(workspace, frontend_workspace, bare)
    instructions_scaffold.scaffold(workspace, bare)
    scaffold_adr_index(workspace, bare)

    result = cycle.apply(workspace, starters="", taken=runner.IDS)
    for member in members:
        add_package(workspace, Path(member).name, declared.get(member))
    bans.reconcile(workspace, load_config(workspace))
    packages = docs_members(load_config(workspace))
    docs_generator.generate(
        workspace,
        packages,
        ci_matrix=resolved.ci_matrix(every_archetype=True),
        work=resolved.docs.work,
    )
    if frontend_workspace is not None:
        node_scaffold.generate_client(workspace, bare)
        node_scaffold.format_node(workspace)
    output.fail_on_errors(workspace)

    directory.mkdir(parents=True, exist_ok=True)
    shutil.copytree(workspace, directory, symlinks=True, dirs_exist_ok=True)
    # Last, so a failed run leaves no repository; the file linters need a root.
    run("git-init", "git", "init", "-q", cwd=directory)
    cycle.record_scaffolded(directory)
    rows = output.change_rows(result.changes)
    _report(directory, resolved, rows)
    printing.success("Created {}", directory)
    printing.detail("cd {}", directory)
    printing.detail("task setup")


def resolve_config(
    name: str,
    *,
    archetype: str,
    backend: str | None,
    frontend: str | None,
    module: str | None,
    config: str | None,
    owner: str | None,
    allow_untested: bool,
) -> KilnConfig:
    """Merge defaults, the `--config` file and the flags for a repository called *name*.

    The owner is *owner* (`--owner`), else the `--config` file's.

    Raises:
        AppException: The archetype is unknown, no owner is given
            (`new.owner-required`), a flag names an untested value, or the
            config is invalid.
    """
    layer_pins_kiln = False
    layer_owner: object = None
    start = read_start(config) if config else None
    if start is not None:
        layer_pins_kiln = bool(DictUtils.get(start, "kiln.ref"))
        layer_owner = DictUtils.get(start, "repository.owner")
        configured = DictUtils.get(start, "repository.name")
        if isinstance(configured, str):
            if configured != name:
                printing.info(
                    "repository name {} from --config (the directory is {})",
                    configured,
                    name,
                )
            name = configured
    manifest = archetypes.load(archetype)
    flags = flag_layer(
        archetype=archetype,
        manifest=manifest,
        allow_untested=allow_untested,
        backend=backend,
        frontend=frontend,
    )
    DictUtils.set(flags, "repository.name", name)
    if not owner and not layer_owner:
        raise AppException(
            "new.owner-required: pass --owner <owner> or set "
            "repository.owner in --config"
        )
    if owner:
        DictUtils.set(flags, "repository.owner", owner)
    if not layer_pins_kiln:
        DictUtils.set(flags, "kiln.ref", kiln_ref.resolve(archetypes.KILN_REF))
        DictUtils.set(flags, "kiln.track", archetypes.KILN_REF)
    if module is not None:
        DictUtils.set(flags, "archetype.module", module)
    package = module or module_name(name)
    for key, value in python_starter.starter_flags(archetype, name, package).items():
        DictUtils.set(flags, key, value)
    if manifest.layout == "docs":
        DictUtils.set(flags, "ci", {"sonar": False, "release": "none"})
    return ConfigManager().resolve(flags=flags, start=start)


def _summary(directory: Path, rows: list[tuple[str, str | None]]) -> None:
    """Print a table of what `new` will create, leaving out each value that is None."""
    console.table(
        "Setting",
        "Value",
        rows=[(name, value) for name, value in rows if value is not None],
        title=f"Create {console.escape(str(directory))}",
    )


def _report(directory: Path, config: KilnConfig, rows: list[dict[str, str]]) -> None:
    """Print or emit *rows*: JSON in JSON mode, else the resolved TOML and a line each."""
    payload = {
        "root": str(directory.resolve()),
        "config": config.to_document(),
        "artifacts": rows,
    }

    def text() -> None:
        printing.verbatim(DocumentUtils.dumps(config.to_document(), ConfigFormat.TOML))
        for row in rows:
            printing.info("{} {} {}", row["key"], row["kind"], row["action"])

    output.emit(payload, text)


STAGING = ".staging"
"""Where `kiln new` builds a repository, beneath the invocation directory."""


def _stage(name: str) -> Path:
    """Create `.staging/<name>/{backend,frontend,workspace}`; return `workspace`.

    Staging is review state: it is never reused, cleaned or moved here.

    Raises:
        AppException: `.staging/<name>/` already exists.
    """
    staging = Path.cwd() / STAGING
    run = staging / name
    if run.exists():
        raise AppException("{} already exists; staging is never reused", run)
    staging.mkdir(exist_ok=True)
    # Anchor the rule so Nx's scanner does not ignore every descendant file.
    (staging / ".gitignore").write_text("/*\n", encoding="utf-8")
    for part in ("backend", "frontend", "workspace"):
        (run / part).mkdir(parents=True)
    return run / "workspace"


# `new`'s config-setting flags: every one of them must be backed by a
# registered module's `Option`, verified by `tests/commands/test_new_flags.py`.
FLAG_NAMES = ("archetype", "backend", "frontend")


def flag_layer(
    *,
    archetype: str,
    manifest: archetypes.Archetype,
    allow_untested: bool,
    backend: str | None = None,
    frontend: str | None = None,
) -> dict[str, object]:
    """The dotted-key mapping `new`'s flags set, refusing an untested value.

    `backend`/`frontend` are omitted from the map entirely when `None`, so a
    config value or the archetype's own default survives an omitted CLI
    selector.
    """
    all_options = {
        option.flag: option
        for module in builtin().modules
        for option in module.options()
    }
    provided: dict[str, str | None] = {
        "archetype": archetype,
        "backend": backend,
        "frontend": frontend,
    }
    untested: list[str] = []
    flags: dict[str, object] = {}
    for flag_name in FLAG_NAMES:
        value = provided[flag_name]
        if value is None:
            continue
        if value in manifest.untested.get(flag_name, []) and not allow_untested:
            untested.append(f"--{flag_name}={value}")
            continue
        option = all_options[flag_name]
        key = option.key.replace("<archetype>", archetype)
        DictUtils.set(flags, key, value)
    if untested:
        raise AppException(
            "untested value(s) {} — pass --allow-untested to proceed",
            ", ".join(untested),
        )
    return flags
