"""The seeded starter source `python` writes once, at `kiln new`."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import Artifact, ArtifactKind
from rn_forge.commons.generation.templated import TemplateArtifact, render_artifacts
from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.text.templates import TemplateEngine

from rn_forge.kiln import archetypes
from rn_forge.kiln.config import (
    KilnConfig,
    api_module,
    api_settings,
    backend_row,
    member_module,
    members,
    package_module,
    program_name,
)

__all__ = ["render", "seedable", "starter_flags"]

_TOOL_SRC = {
    "main.py": "main_tool.py.j2",
    "commands/__init__.py": "commands_init.py.j2",
    "commands/hello.py": "hello.py.j2",
    "product.py": "product.py.j2",
}
_TOOL_TESTS = {
    "test_cli.py": "test_cli.py.j2",
    "test_product.py": "test_product.py.j2",
}
_APP_SRC = {
    "main.py": "main_app.py.j2",
    "commands/__init__.py": "commands_init.py.j2",
    "commands/hello.py": "hello.py.j2",
}
_APP_TESTS = {"test_cli.py": "test_cli.py.j2"}
_LIB_SRC = {"settings.py": "settings.py.j2"}
_LIB_TESTS = {"test_settings.py": "test_settings.py.j2"}
_API_SRC = {
    "app.py": "fastapi/app.py.j2",
    "http/__init__.py": "fastapi/http_init.py.j2",
    "http/items.py": "fastapi/items.py.j2",
    "domain/__init__.py": "fastapi/domain_init.py.j2",
    "domain/errors.py": "fastapi/errors.py.j2",
}
_API_TESTS = {"test_app.py": "fastapi/test_app.py.j2"}


def seedable(package_dir: Path, starter: Collection[str]) -> bool:
    """Whether *package_dir* is still a fresh package.

    True when *package_dir* is a directory and every `*.py` file directly in it
    is `__init__.py` or named in *starter*.
    """
    if not package_dir.is_dir():
        return False
    allowed = {"__init__.py", *starter}
    return all(path.name in allowed for path in package_dir.glob("*.py"))


def render(config: KilnConfig, root: Path) -> list[Artifact]:
    """Render the starter source for *config* at *root*.

    Returns `SEEDED` artifacts, or `[]` for an archetype with no starter or a
    package that already holds product code.
    """
    engine = TemplateEngine.cached(package="rn_forge.kiln.modules.python")
    if config.manifest.layout == "single":
        tool = config.lifecycle
        package = package_module(config)
        return _render(
            engine,
            root,
            base="",
            module=package,
            src=_TOOL_SRC if tool else _APP_SRC,
            tests=_TOOL_TESTS if tool else _APP_TESTS,
            context={
                "name": config.name,
                "program": program_name(config),
                "package": package,
            },
        )
    if config.manifest.layout == "workspace":
        artifacts: list[Artifact] = []
        for member in members(config):
            module = member_module(config, member)
            artifacts += _render(
                engine,
                root,
                base=f"{member}/",
                module=module,
                src=_LIB_SRC,
                tests=_LIB_TESTS,
                context={"name": config.name, "module": module},
            )
        return artifacts
    if config.manifest.layout == "web":
        api = api_settings(config)
        row = backend_row(config)
        if api is None or row is None or not row.starter:
            return []
        module = api_module(config)
        assert module is not None  # a web layout implies an API member
        return _render(
            engine,
            root,
            base=f"{api.api_dir}/",
            module=module,
            src=_API_SRC,
            tests=_API_TESTS,
            context={"name": config.name, "module": module},
        )
    return []


def _render(
    engine: TemplateEngine,
    root: Path,
    *,
    base: str,
    module: str,
    src: Mapping[str, str],
    tests: Mapping[str, str],
    context: Mapping[str, object],
) -> list[Artifact]:
    package_dir = module.replace(".", "/")
    if not seedable(root / f"{base}src" / package_dir, src):
        return []
    files = {f"{base}src/{package_dir}/{n}": t for n, t in src.items()}
    files |= {f"{base}tests/{n}": t for n, t in tests.items()}
    return render_artifacts(
        engine,
        context,
        [
            TemplateArtifact(path, ArtifactKind.SEEDED, template=f"starter/{template}")
            for path, template in files.items()
        ],
    )


def starter_flags(
    archetype: str,
    name: str,
    package: str,
    start: Mapping[str, Any] | None = None,
) -> dict[str, object]:
    """The `cli` and `lifecycle` config a new *archetype* repository starts with.

    *start* is the contents of the `--config` file. Its `cli.name` and
    `cli.help` are left out, so that they survive the merge.

    Raises:
        AppException: *start* sets `cli.distribution`, `cli.commands` or
            `lifecycle.product` to something else than the repository starts
            with (`new.config-later`).
    """
    flags: dict[str, object] = {}
    later: list[str] = []
    manifest = archetypes.load(archetype)
    given = start or {}
    if manifest.layout == "single":
        program = DictUtils.get(given, "cli.name") or name
        cli: dict[str, object] = {
            "name": name,
            "help": f"The {program} command line.",
            "distribution": name,
            "commands": [
                {"name": "hello", "target": f"{package}.commands.hello:hello"}
            ],
        }
        later += _differing(given, "cli", cli, ("distribution", "commands"))
        for key in ("name", "help"):
            if DictUtils.get(given, f"cli.{key}") is not None:
                del cli[key]
        flags["cli"] = cli
    if manifest.lifecycle:
        lifecycle = {"product": f"{package}.product:PRODUCT"}
        later += _differing(given, "lifecycle", lifecycle, ("product",))
        flags["lifecycle"] = lifecycle
    if later:
        raise AppException(
            f"new.config-later: {', '.join(later)} in --config names something "
            "that this repository does not have yet — leave it out, and set it "
            "after kiln has created the repository"
        )
    return flags


def _differing(
    given: Mapping[str, Any],
    table: str,
    created: Mapping[str, object],
    keys: tuple[str, ...],
) -> list[str]:
    """The dotted *keys* of *table* that *given* sets to another value than *created*."""
    found: list[str] = []
    for key in keys:
        value = DictUtils.get(given, f"{table}.{key}")
        if value is not None and value != created[key]:
            found.append(f"{table}.{key}")
    return found
