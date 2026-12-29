"""`task-layout` — the calls from kiln's task files into the repository's own.

kiln's rendered Taskfiles are held to their shape by the render tests and by
`generated`. This check reads the repository's `tasks.includes` files and
`tasks.extra_refs`, and, to follow a call into kiln's own tasks, the committed
`Taskfile.yml` and the files it includes. With neither setting it reads nothing.

1. Every owned include's `taskfile` exists.
2. Every `extra_refs` target into an owned namespace names a task the owned
   file defines.
3. Tasks and root verbs form no reference cycle. A root verb's edges are the
   calls of its task in `Taskfile.yml` and its `extra_refs`; a `task:` call to
   a root verb from any other task is an edge to that verb.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln.config import KilnConfig, root_verbs
from rn_forge.kiln.constants import CONFIG_PATH
from rn_forge.kiln.modules.tasks.taskfile import include_map, task_refs, task_specs

__all__ = ["CODE", "NAME", "check"]

NAME = "task-layout"
CODE = "taskgraph"


def _split(target: str) -> tuple[str | None, str]:
    """The namespace and task of an `extra_refs` target; a bare one has no namespace."""
    namespace, sep, task = target.removeprefix(":").partition(":")
    return (namespace, task) if sep else (None, namespace)


def _document(path: Path) -> object:
    """The Taskfile at *path*, or `None` if there is no file."""
    if not path.is_file():
        return None
    return YamlUtils.read_file(path, encoding="utf-8")


def _graph(root: Path, files: dict[str, str]) -> dict[str, object]:
    """Every task of `Taskfile.yml` and the files it and the config include, by qualified name."""
    document = _document(root / "Taskfile.yml")
    graph = dict(task_specs(document))
    for namespace, path in {**include_map(document), **files}.items():
        specs = task_specs(_document(root / path))
        graph.update({f"{namespace}:{name}": spec for name, spec in specs.items()})
    return graph


def _edges(
    config: KilnConfig, graph: dict[str, object], verbs: tuple[str, ...]
) -> dict[str, list[str]]:
    """The reference graph: every task, and one node per root verb."""
    calls: dict[str, list[str]] = {}
    for name, spec in graph.items():
        namespace, sep, _ = name.partition(":")
        calls[name] = [
            f"{namespace}:{ref}"
            if sep and not ref.startswith(":") and f"{namespace}:{ref}" in graph
            else ref.removeprefix(":")
            for ref in task_refs(spec)
        ]
    for verb in verbs:
        extra = (t.removeprefix(":") for t in config.tasks.extra_refs.get(verb, []))
        calls[verb] = list(dict.fromkeys([*calls.get(verb, []), *extra]))
    return {
        name: [ref for ref in refs if ref in graph or ref in verbs]
        for name, refs in calls.items()
    }


def _cycles(edges: dict[str, list[str]], files: dict[str, str]) -> list[Finding]:
    findings: list[Finding] = []
    reported: set[frozenset[str]] = set()
    visited: set[str] = set()

    def visit(node: str, stack: list[str]) -> None:
        if node in stack:
            cycle = [*stack[stack.index(node) :], node]
            if frozenset(cycle) not in reported:
                reported.add(frozenset(cycle))
                owned = next(
                    (
                        files[namespace]
                        for namespace, sep, _ in (m.partition(":") for m in cycle)
                        if sep and namespace in files
                    ),
                    CONFIG_PATH.as_posix(),
                )
                findings.append(
                    Finding(
                        f"{CODE}.cycle",
                        Severity.ERROR,
                        f"task reference cycle: {' -> '.join(cycle)}",
                        path=owned,
                    )
                )
            return
        if node in visited:
            return
        visited.add(node)
        for target in edges[node]:
            visit(target, [*stack, node])

    for node in sorted(edges):
        visit(node, [])
    return findings


def check(config: KilnConfig, root: Path) -> list[Finding]:
    """Hold the repository's own includes and extra calls to the config."""
    if not config.tasks.includes and not config.tasks.extra_refs:
        return []
    files = {i.namespace: Path(i.taskfile).as_posix() for i in config.tasks.includes}
    graph = _graph(root, files)
    findings = [
        Finding(
            f"{CODE}.missing-include",
            Severity.ERROR,
            f"include `{namespace}` points at `{path}`, which does not exist",
            path=path,
        )
        for namespace, path in files.items()
        if not (root / path).is_file()
    ]
    for verb, targets in sorted(config.tasks.extra_refs.items()):
        for target in targets:
            namespace, task = _split(target)
            if (
                namespace in files
                and (root / files[namespace]).is_file()
                and f"{namespace}:{task}" not in graph
            ):
                findings.append(
                    Finding(
                        f"{CODE}.unresolved",
                        Severity.ERROR,
                        f"`tasks.extra_refs.{verb}` calls `{target}`, which "
                        f"`{files[namespace]}` does not define",
                        path=files[namespace],
                    )
                )
    verbs = root_verbs(config)
    return findings + _cycles(_edges(config, graph, verbs), files)
