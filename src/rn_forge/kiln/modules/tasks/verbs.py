"""The root verbs `Taskfile.yml` renders, from one table."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

__all__ = ["RootTask", "root_tasks"]


@dataclass(frozen=True, slots=True)
class RootTask:
    """One root verb as the Taskfile renders it."""

    name: str
    desc: str
    cmds: tuple[str, ...]
    """Each a task reference (`python:lint`), in order."""
    step: str | None = None
    """The task each command is preceded by, with `vars: {STEP, N, OF}`: `workspace:banner` for `validate`, `workspace:step` for `lint`; `N` is the 1-based index and `OF` the count, after `extra_refs` are appended."""
    deps: tuple[str, ...] = ()
    """Run in parallel instead of `cmds` (`dev`)."""
    prompt: str | None = None
    """Asked before the task runs; `--yes` answers it, and no answer fails the task (`clean`)."""
    passes: str | None = None
    """A variable each command hands on to the task it calls."""


_DESCS: dict[str, dict[str, str]] = {
    "sync": {
        "default": "Re-install exactly what the lock files list, and prune the toolchain caches in the repository.",
    },
    "setup": {
        "docs_site": "Install the docs tooling.",
        "node_lib": "Install the pnpm workspace and the docs tooling.",
        "default": "Install the project and its dev + docs dependency groups.",
    },
    "format": {
        "docs_site": "Format TOML, YAML and Markdown prose in place.",
        "node_lib": "Format Prettier-formatted files, TOML, YAML and Markdown prose in place.",
        "web_app": "Format Python code, Prettier-formatted files, TOML, YAML and Markdown prose in place.",
        "default": "Format Python code, TOML, YAML and Markdown prose in place.",
    },
    "typecheck": {
        "node_lib": "Type-check every project through its Angular build.",
        "web_app": "Type-check the API in pyright strict mode and the frontend through its Angular build.",
        "workspace": "Type-check each package in pyright strict mode.",
        "default": "Static type-check the package in pyright strict mode.",
    },
    "test": {
        "node_lib": "Run every project's tests with Nx.",
        "web_app": "Run the API's pytest suite and the frontend's tests; pytest arguments after -- go to the API suite.",
        "workspace": "Run each package's pytest suite, or one package's with pytest arguments (pass -- <package> [args]).",
        "default": "Run the pytest suite, or pass pytest arguments after --.",
    },
    "test:coverage": {
        "node_lib": "Run every project's tests, writing lcov reports to coverage/.",
        "web_app": "Run both test suites with coverage reports (used by CI/Sonar).",
        "workspace": "Run each package's tests with coverage, combined into one XML report (used by CI/Sonar).",
        "default": "Run the pytest suite with an XML coverage report (used by CI/Sonar).",
    },
    "build": {
        "docs_site": "Build the docs site.",
        "workspace": "Build one package's wheel and sdist into dist/ (pass -- <package>), or every package's.",
        "node_lib": "Build every project with Nx.",
        "web_app": "Build the API's wheel and sdist, and the frontend.",
        "default": "Build the wheel and sdist into dist/.",
    },
    "version": {
        "workspace": "Print one package's version (pass -- <package>), or every package's; or bump a package, stamp its CHANGELOG.md [Unreleased] section and format it (pass -- patch|minor|major|x.y.z <package>).",
        "node_lib_independent": "Print each publishable project's version, or bump one, stamp its CHANGELOG.md [Unreleased] section and format it (pass -- patch|minor|major|x.y.z <project>).",
        "node_lib": "Print the publishable projects' version, or bump it, stamp its CHANGELOG.md [Unreleased] section and format it (pass -- patch|minor|major|x.y.z).",
        "default": "Print the package version, or bump it, stamp its CHANGELOG.md [Unreleased] section and format it (pass -- patch|minor|major|x.y.z).",
    },
    "clean": {
        "default": "Remove build outputs, caches, the docs site and the installed environments, after asking; run task setup after.",
    },
    "dev": {
        "default": "Run the API and the frontend dev servers together; Ctrl-C stops both.",
    },
}

_LINT_BODY = "Markdown, TOML and YAML formatting, kiln's checks"
_LINT_CHECKS = "(generated files, task layout, CI, dependencies, docs)"


def _desc(verb: str, context: Mapping[str, Any]) -> str:
    table = _DESCS[verb]
    flags = {
        **{key: bool(context[key]) for key in ("docs_site", "node_lib", "web_app")},
        "workspace": bool(context["workspace"]),
        "node_lib_independent": bool(context["node_lib"])
        and context["release_group"] == "independent",
    }
    return next(
        (text for variant, text in table.items() if flags.get(variant)),
        table["default"],
    )


def _lint_desc(context: Mapping[str, Any]) -> str:
    docs_site = context["docs_site"]
    if docs_site:
        body = f"{_LINT_BODY} (generated files, task layout, CI, docs)"
    elif context["node_lib"]:
        body = f"Nx projects, Prettier formatting, {_LINT_BODY}"
    elif context["web_app"]:
        client = ", the generated API client" if context["backend_client"] else ""
        body = (
            "Python, imports, the frontend's Nx lint, Prettier formatting"
            f"{client}, {_LINT_BODY} {_LINT_CHECKS}"
        )
    else:
        body = f"Python, imports, {_LINT_BODY} {_LINT_CHECKS}"
    suffix = ""
    if not docs_site:
        suffix = ", dependency vulnerabilities"
        if "licenses" in context["checks"]:
            suffix += ", dependency licences"
    return f"Every lint — {body}, workflow security{suffix}."


def _refs(context: Mapping[str, Any], verb: str) -> tuple[str, ...]:
    return tuple(context["extra_refs"].get(verb, ()))


def _task(context: Mapping[str, Any], verb: str, *cmds: str) -> RootTask:
    return RootTask(verb, _desc(verb, context), (*cmds, *_refs(context, verb)))


def _validate(context: Mapping[str, Any]) -> RootTask:
    docs_site = context["docs_site"]
    gate = ["lint"] if docs_site else ["lint", "typecheck", "workspace:test"]
    cmds = (*gate, "docs:build", *_refs(context, "validate"))
    gates = "lint, docs build" if docs_site else "lint, typecheck, test, docs build"
    desc = f"The aggregate gate — {gates}. Any failure fails."
    if not docs_site:
        desc += " Tests that already passed on the same code are skipped."
    return RootTask("validate", desc, cmds, step="workspace:banner")


def _validate_quick(context: Mapping[str, Any]) -> RootTask:
    cmds = (
        "lint",
        "typecheck",
        "workspace:test:quick",
        *_refs(context, "validate:quick"),
    )
    if context["node_lib"]:
        gates = "lint, typecheck and test, without the docs build."
    elif context["web_app"]:
        gates = "lint, typecheck, and the tests, except pytest tests marked slow."
    else:
        gates = "lint, typecheck, and the tests not marked slow."
    desc = (
        f"The quick gate for while you work — {gates}"
        " Run task validate before you push."
    )
    return RootTask("validate:quick", desc, cmds, step="workspace:banner")


def _lint(context: Mapping[str, Any]) -> RootTask:
    node = context["node"]
    py = not context["node_lib"] and not context["docs_site"]
    licenses = "licenses" in context["checks"]
    cmds = (
        *(["python:lint", "python:lint:imports"] if py else []),
        *(["node:lint", "node:lint:format"] if node else []),
        *(
            ["web:client:check"]
            if context["web_app"] and context["backend_client"]
            else []
        ),
        "quality:lint:markdown",
        "quality:lint:toml",
        "quality:lint:yaml",
        "kiln:doctor",
        "ci:lint:workflows",
        *(["python:lint:audit"] if py else []),
        *(["node:lint:audit"] if node else []),
        *(["python:lint:licenses"] if licenses and py else []),
        *(["node:lint:licenses"] if licenses and node else []),
        *_refs(context, "lint"),
    )
    return RootTask("lint", _lint_desc(context), cmds, step="workspace:step")


def _gates(context: Mapping[str, Any]) -> list[RootTask]:
    """The verbs a `docs-site` does not render: they act on code."""
    node_lib = context["node_lib"]
    node = context["node"]

    def calls(verb: str, node_verb: str | None = None) -> list[str]:
        return [
            *([] if node_lib else [f"python:{verb}"]),
            *([f"node:{node_verb or verb}"] if node else []),
        ]

    return [
        _task(context, "typecheck", *calls("typecheck")),
        replace(_task(context, "test", *calls("test")), passes="SKIP_SLOW"),
        _task(context, "test:coverage", *calls("test:coverage", "test")),
    ]


def root_tasks(context: Mapping[str, Any]) -> list[RootTask]:
    """The root verbs, in Taskfile order, for a task-module render context."""
    docs_site = bool(context["docs_site"])
    node_lib = bool(context["node_lib"])
    node = bool(context["node"])
    py = not node_lib and not docs_site
    tasks = [
        _task(context, "setup", "sync"),
        _task(context, "sync", "python:sync", *(["node:sync"] if node else [])),
        _validate(context),
        *([] if docs_site else [_validate_quick(context)]),
        _lint(context),
        _task(
            context,
            "format",
            *(["python:format"] if py else []),
            *(["node:format"] if node else []),
            "quality:format:markdown",
            "quality:format:toml",
            "quality:format:yaml",
        ),
    ]
    if not docs_site:
        tasks += _gates(context)
    tasks.append(
        _task(
            context,
            "build",
            *(["python:build"] if py else []),
            *(["docs:build"] if docs_site else []),
            *(["node:build"] if node else []),
        )
    )
    if not docs_site:
        tasks.append(
            _task(context, "version", "node:version" if node_lib else "python:version")
        )
    tasks.append(
        RootTask(
            "clean",
            _desc("clean", context),
            (
                *_refs(context, "clean"),
                "workspace:clean",
                "docs:clean",
                *(["node:clean"] if node else []),
                "python:clean",
            ),
            prompt="Remove build outputs, caches and the installed environments? Run task setup after.",
        )
    )
    if context["web_app"]:
        tasks.append(
            RootTask("dev", _desc("dev", context), (), deps=("api:dev", "web:dev"))
        )
    return tasks
