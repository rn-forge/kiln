"""Render and validate every shipped archetype x flag cell of kiln's templates.

Usage: golden_matrix.py {render,validate} [REF] [--archetype NAME]
       golden_matrix.py parity
       golden_matrix.py snapshots

Cells land in `.goldens/<ref_dir>/<cell name>/`, beneath the repository root.
`--archetype` takes only that archetype's cells.
`parity` compares the working `node-lib` and web-app cells' shared files, and the
Python cells' task names and tool tables against `python-tool`.
`snapshots` renders every cell in process, with no subprocess and no network, and
replaces `tests/fixtures/snapshots/<cell name>/` with the files it leaves.
"""

from __future__ import annotations

import copy
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest import mock

from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln.config import docs_members

ROOT = Path(__file__).resolve().parent.parent
GOLDENS = ROOT / ".goldens"
SNAPSHOTS = ROOT / "tests" / "fixtures" / "snapshots"
SNAPSHOT_REF = "0" * 40
"""The `kiln.ref` a snapshot pins: resolving a real one runs `git ls-remote` against GitHub."""
SNAPSHOT_EXCLUDED = (
    ".rn-forge/kiln/state.json",
    ".rn-forge/kiln/state.lock",
    ".rn-forge/kiln/backups/",
    ".rn-forge/kiln/rendered/",
)
"""Run state, not artifacts; an entry ending in `/` excludes everything beneath it."""
SNAPSHOT_UPDATE = (
    "run task self:snapshots:update, then review and commit the snapshot diff"
)
LIB_ORIGIN = "https://github.com/rn-forge/golden-lib"
LIB_PACKAGES = ("golden-alpha", "golden-beta")
PARITY_FILES = (
    "nx.json",
    "package.json",
    "pnpm-workspace.yaml",
    "eslint.config.mjs",
    "tsconfig.base.json",
    ".nvmrc",
    ".gitignore",
    ".vscode/extensions.json",
    "tasks/node.yml",
)
WEB_ONLY_DEPENDENCY = "@rn-forge/ng"
"""The `package.json` `dependencies` entry only the web side may carry."""
WEB_ONLY_DEV_DEPENDENCY = "@hey-api/openapi-ts"
"""The `package.json` `devDependencies` entry only the web side may carry."""
WEB_ONLY_ESLINT_LINE = "  { ignores: ['**/src/app/api/client'] },"
"""The `eslint.config.mjs` line only the web side may carry."""
WEB_ONLY_CLEAN_PATH = "apps/web/dist"
"""The path only the web side's `clean` task may also remove, at the end of its command."""
SNAPSHOT_PARITY_FILES = (".gitignore", "tasks/node.yml")
"""The `PARITY_FILES` that kiln renders, and so the snapshots hold."""
LIB_ONLY_TASKS = ("version",)
"""Tasks in the lib side's `tasks/node.yml` that the web side does not render, because only a library publishes."""
WEB_ONLY_GITIGNORE_GROUPS = ("# Python tool caches", "# Coverage output")
"""`.gitignore` groups only an archetype with Python code renders."""
PYTHON_TESTS_GLOBS = ("tests/*", "**/tests/*")
"""The two spellings of the ruff `per-file-ignores` key for the tests directory, which differ by layout. Both normalize to the first before comparing."""
LIB_ONLY_DEV_GROUP = ({"include-group": "workspace"}, "coverage[toml]>=")
"""The `python-lib` dev-group entries no other cell has. The string matches by prefix, so a raised floor is not a difference."""
LIB_ONLY_TOOL_KEYS = (("pyright", "include"), ("pytest", "testpaths"))
"""The `[tool]` keys only `python-lib` sets, because its code lives in `packages/`."""
PYTHON_REFERENCE = "python-tool"
LIB_MISSING_BANS = ("typer.Argument", "typer.Option", "typer.Typer")
"""The ruff `banned-api` entries `python-lib` does not render, because its packages do not declare `rn-forge-cli`."""


@dataclass(frozen=True)
class Cell:
    """One archetype at one set of flags."""

    name: str
    archetype: str
    flags: tuple[tuple[str, str], ...] = ()


def _cell(archetype: str, *flags: tuple[str, str]) -> Cell:
    name = archetype + "".join(f"-{flag}={value}" for flag, value in flags)
    return Cell(name, archetype, flags)


CELLS: tuple[Cell, ...] = (
    _cell("python-app"),
    _cell("python-tool"),
    _cell("python-lib"),
    _cell("python-web-api", ("backend", "fastapi")),
    _cell("python-web-app", ("backend", "fastapi"), ("frontend", "angular")),
    _cell("node-lib"),
    _cell("docs-site"),
)


def run(cmd: list[str], cwd: Path) -> bool:
    """Run *cmd* in *cwd*, streaming its output; True when it exits 0."""
    # The `uv run` around this script holds the uv cache's lock, so a cell must not prune it.
    env = {**os.environ, "KILN_SKIP_PRUNE": "1"}
    return subprocess.run(cmd, cwd=cwd, env=env, check=False).returncode == 0


def ref_dir(ref: str) -> str:
    """The directory name for *ref*; the current checkout is `working`."""
    return ref.replace("/", "-") if ref else "working"


def _require(cmd: list[str], cwd: Path) -> None:
    if not run(cmd, cwd):
        raise RuntimeError(f"failed in {cwd}: {' '.join(cmd)}")


def render_cell(cell: Cell, dest: Path, kiln_cmd: list[str]) -> None:
    """Render *cell* into *dest*, replacing what is there.

    Raises:
        RuntimeError: A step failed.
    """
    if dest.exists():
        _remove(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    # The directory name becomes the repository name, which cannot hold `=`.
    built = dest.parent / dest.name.replace("=", "-")
    if built.exists():
        _remove(built)
    shutil.rmtree(dest.parent / ".staging" / built.name, ignore_errors=True)
    new = [
        *kiln_cmd,
        "new",
        built.name,
        "--archetype",
        cell.archetype,
        "--owner",
        "rn-forge",
        "--allow-untested",
    ]
    for flag, value in cell.flags:
        new += [f"--{flag}", value]
    _require([*new, "--yes"], dest.parent)
    # `task lint` formats the files git lists, so every cell is a repository.
    _require(["git", "init", "-q"], built)
    if cell.archetype == "python-lib":
        _require(["git", "remote", "add", "origin", LIB_ORIGIN], built)
        for package in LIB_PACKAGES:
            _require([*kiln_cmd, "generate", "package", package], built)
    if built != dest:
        built.rename(dest)
    shutil.rmtree(dest.parent / ".staging", ignore_errors=True)


def _remove(path: Path, attempts: int = 3) -> None:
    """`rmtree` *path*, retrying: a just-validated cell's `.uv-cache` or `.venv`
    can still be written to for a moment, which fails with "Directory not empty".
    """
    for attempt in range(1, attempts + 1):
        try:
            shutil.rmtree(path)
            return
        except OSError:
            if attempt == attempts:
                raise
            time.sleep(1)


def render(ref: str, out_root: Path, cells: tuple[Cell, ...] = CELLS) -> list[Path]:
    """Render *cells* of *ref* (the working tree when empty) beneath *out_root*.

    Raises:
        RuntimeError: A step failed.
    """
    target = out_root / ref_dir(ref)
    if not ref:
        return _render_all(target, ["uv", "run", "--project", str(ROOT), "kiln"], cells)
    temp = Path(tempfile.mkdtemp(prefix="kiln-golden-"))
    worktree = temp / "tree"
    try:
        _require(["git", "worktree", "add", "--detach", str(worktree), ref], ROOT)
        try:
            _require(["uv", "sync"], worktree)
            return _render_all(
                target, ["uv", "run", "--project", str(worktree), "kiln"], cells
            )
        finally:
            run(["git", "worktree", "remove", "--force", str(worktree)], ROOT)
    finally:
        shutil.rmtree(temp, ignore_errors=True)


def _render_all(
    target: Path, kiln_cmd: list[str], cells: tuple[Cell, ...]
) -> list[Path]:
    paths: list[Path] = []
    for cell in cells:
        render_cell(cell, target / cell.name, kiln_cmd)
        paths.append(target / cell.name)
    return paths


def _working_overrides() -> tuple[str, ...]:
    """The `task` arguments that make a cell run this environment's `kiln` and `kiln-devops`."""
    # A cell pins the pushed branch, which lacks the changes under test.
    bin_dir = Path(sys.executable).parent
    return (
        f"KILN={shlex.quote(str(bin_dir / 'kiln'))}",
        f"DEVOPS={shlex.quote(str(bin_dir / 'kiln-devops'))}",
    )


def _check(cell_dir: Path, overrides: tuple[str, ...]) -> tuple[bool, bool, bool]:
    if not cell_dir.is_dir():
        return False, False, False
    # `-t` stops a cell with no Taskfile from running an ancestor's.
    task = ["task", "-t", "Taskfile.yml"]
    synced = run([*task, "setup", *overrides], cell_dir) and run(
        [*task, "validate", *overrides], cell_dir
    )
    linted = run(["actionlint"], cell_dir)
    return synced, linted, run([*task, "docs:build", *overrides], cell_dir)


def validate(ref: str, out_root: Path, cells: tuple[Cell, ...] = CELLS) -> int:
    """Validate the rendered *cells* of *ref*, print one table, and return 1 on any failure.

    The working cells run this environment's `kiln`; a named ref's run the one they pin.
    """
    overrides = () if ref else _working_overrides()
    target = out_root / ref_dir(ref)
    mark = {True: "PASS", False: "FAIL"}
    rows: list[tuple[str, ...]] = [
        ("cell", "setup+validate", "actionlint", "docs", "result")
    ]
    failed = False
    for cell in cells:
        results = _check(target / cell.name, overrides)
        failed = failed or not all(results)
        rows.append((cell.name, *(mark[r] for r in results), mark[all(results)]))
    widths = [max(len(row[i]) for row in rows) for i in range(5)]
    for row in rows:
        print(" | ".join(text.ljust(width) for text, width in zip(row, widths)))
    return 1 if failed else 0


def normalize(text: str, name: str, target: str) -> str:
    """Rename *name* (and its module form) to *target*.

    A cell's name can equal its archetype (`python-app`), so *name* is mapped
    directly onto *target* rather than through a placeholder.
    """
    text = text.replace(name, target)
    text = text.replace(name.replace("-", "_"), target.replace("-", "_"))
    return text


def _snapshot_kept(relative: str) -> bool:
    return not any(
        relative.startswith(entry) if entry.endswith("/") else relative == entry
        for entry in SNAPSHOT_EXCLUDED
    )


def snapshot_files(cell: Cell) -> dict[str, bytes]:
    """Render *cell* in process and return its files, POSIX path to bytes, sorted by path.

    This is `kiln new --yes` without its subprocess steps (`uv init`, Nx, pnpm,
    `git init`) and with `kiln.ref` pinned to `SNAPSHOT_REF`; a `python-lib`
    cell is the bare workspace, with no member packages. The `kiln` modules are
    imported here, at call time, so the other commands never load them.
    """
    from rn_forge.kiln.commands.new import resolve_config
    from rn_forge.kiln.composition import catalog, cycle
    from rn_forge.kiln.composition.manager import load as load_config
    from rn_forge.kiln.modules.core import kiln_ref
    from rn_forge.kiln.modules.docs import generate as docs_generator
    from rn_forge.kiln.modules.docs.scaffold import scaffold_adr_index
    from rn_forge.kiln.modules.instructions import scaffold as instructions_scaffold
    from rn_forge.kiln.modules.python import bans
    from rn_forge.kiln.modules.python import scaffold as python_scaffold

    options = dict(cell.flags)
    with tempfile.TemporaryDirectory(prefix="kiln-snapshot-") as temp:
        # The directory name becomes the repository name, which cannot hold `=`.
        workspace = Path(temp) / cell.name.replace("=", "-")
        workspace.mkdir()
        with mock.patch.object(kiln_ref, "resolve", lambda _ref: SNAPSHOT_REF):
            resolved = resolve_config(
                workspace.name,
                archetype=cell.archetype,
                backend=options.get("backend"),
                frontend=options.get("frontend"),
                module=None,
                config=None,
                owner="rn-forge",
                allow_untested=True,
            )
        bare = python_scaffold.without_members(resolved)
        catalog.write(workspace, bare)
        instructions_scaffold.scaffold(workspace, bare)
        scaffold_adr_index(workspace, bare)
        cycle.apply(workspace, starters="")
        bans.reconcile(workspace, load_config(workspace))
        packages = docs_members(load_config(workspace))
        docs_generator.generate(
            workspace,
            packages,
            ci_matrix=resolved.ci_matrix(every_archetype=True),
        )
        files = {
            path.relative_to(workspace).as_posix(): path.read_bytes()
            for path in workspace.rglob("*")
            if path.is_file()
        }
    return {k: files[k] for k in sorted(files) if _snapshot_kept(k)}


def write_snapshots(root: Path = SNAPSHOTS) -> None:
    """Replace `root / <cell name>` with `snapshot_files` for every cell."""
    for cell in CELLS:
        target = root / cell.name
        if target.exists():
            shutil.rmtree(target)
        for relative, data in snapshot_files(cell).items():
            file = target / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)


def snapshot_diff(cell: Cell, root: Path = SNAPSHOTS) -> list[str]:
    """One sorted line per file where `root / <cell name>` differs from a fresh render.

    Each line is `changed|added|removed: <cell name>/<path>`; a missing cell
    directory reports every rendered file as `added`.
    """
    fresh = snapshot_files(cell)
    base = root / cell.name
    committed = (
        {
            path.relative_to(base).as_posix(): path.read_bytes()
            for path in base.rglob("*")
            if path.is_file()
        }
        if base.is_dir()
        else {}
    )
    lines = [f"added: {cell.name}/{k}" for k in fresh.keys() - committed.keys()]
    lines += [f"removed: {cell.name}/{k}" for k in committed.keys() - fresh.keys()]
    lines += [
        f"changed: {cell.name}/{k}"
        for k in fresh.keys() & committed.keys()
        if fresh[k] != committed[k]
    ]
    return sorted(lines, key=lambda line: line.split(": ", 1)[1])


def _without_groups(text: str) -> str:
    """*text* without each `WEB_ONLY_GITIGNORE_GROUPS` group: its comment line through the next blank line."""
    lines = text.splitlines(keepends=True)
    kept: list[str] = []
    skipping = False
    for line in lines:
        if skipping:
            skipping = line.strip() != ""
        elif line.rstrip("\n") in WEB_ONLY_GITIGNORE_GROUPS:
            skipping = True
        else:
            kept.append(line)
    return "".join(kept)


def _allow_clean(tasks: dict[str, Any], web: bool) -> None:
    """Drop the `clean` task's `desc`, and on the web side the `WEB_ONLY_CLEAN_PATH` that ends a command."""
    clean = tasks.get("clean")
    if not isinstance(clean, dict):
        return
    clean.pop("desc", None)
    if web and "cmds" in clean:
        suffix = f" {WEB_ONLY_CLEAN_PATH}"
        clean["cmds"] = [
            cmd.removesuffix(suffix) if isinstance(cmd, str) else cmd
            for cmd in clean["cmds"]
        ]


def _without_eslint_line(data: bytes) -> bytes:
    """*data* without its first `WEB_ONLY_ESLINT_LINE` line."""
    lines = data.decode("utf-8").splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.rstrip("\n") == WEB_ONLY_ESLINT_LINE:
            del lines[index]
            break
    return "".join(lines).encode("utf-8")


def _parity_value(path: Path, relative: str, web: bool) -> object:
    """The comparable form of one parity file: parsed for `.json`, `.yaml` and `.yml`, else its bytes."""
    data = path.read_bytes()
    try:
        if relative.endswith(".json"):
            value = json.loads(data)
            if web and relative == "package.json":
                value["dependencies"].pop(WEB_ONLY_DEPENDENCY, None)
                value["devDependencies"].pop(WEB_ONLY_DEV_DEPENDENCY, None)
            if relative == "package.json":
                value.pop("name", None)
            return value
        if relative.endswith((".yaml", ".yml")):
            value = YamlUtils.load(data.decode("utf-8"))
            if relative == "tasks/node.yml":
                if not web:
                    for name in LIB_ONLY_TASKS:
                        value["tasks"].pop(name, None)
                _allow_clean(value["tasks"], web)
            return value
    except ValueError, KeyError, TypeError, AttributeError:
        pass
    if web and relative == ".gitignore":
        return _without_groups(data.decode("utf-8")).encode("utf-8")
    if web and relative == "eslint.config.mjs":
        return _without_eslint_line(data)
    return data


def _package_name_ok(path: Path) -> bool:
    """False when *path* is a `package.json` whose `name` is not `@<directory name>/source`."""
    try:
        name = json.loads(path.read_bytes()).get("name")
    except OSError, ValueError, AttributeError:
        return True
    if name is None:
        return True
    return name == f"@{path.parent.name.replace('=', '-')}/source"


def parity_cells(
    lib_dir: Path, web_dir: Path, *, files: tuple[str, ...] = PARITY_FILES
) -> list[str]:
    """Differences between the *files* of two cells, one line each, in file order.

    `.json`, `.yaml` and `.yml` files compare parsed, the rest as bytes. The web
    side's `package.json` may carry `@rn-forge/ng` under `dependencies` and
    `WEB_ONLY_DEV_DEPENDENCY` under `devDependencies`, its `eslint.config.mjs`
    the `WEB_ONLY_ESLINT_LINE`, and its `.gitignore` the
    `WEB_ONLY_GITIGNORE_GROUPS`; the lib side's `tasks/node.yml` may carry the
    `LIB_ONLY_TASKS`. The `clean` task's `desc` is not compared, and the web
    side's `clean` may also remove `WEB_ONLY_CLEAN_PATH`. A `package.json`
    `name` is left out of the comparison but must be `@<directory name>/source`,
    with `=` read as `-`.
    """
    lines: list[str] = []
    for relative in files:
        lib, web = lib_dir / relative, web_dir / relative
        if relative == "package.json":
            for side, path in (("lib", lib), ("web", web)):
                if not _package_name_ok(path):
                    lines.append(f"differs: package.json name ({side})")
        if not lib.is_file():
            lines.append(f"missing in lib: {relative}")
        if not web.is_file():
            lines.append(f"missing in web: {relative}")
        if (
            lib.is_file()
            and web.is_file()
            and _parity_value(lib, relative, False)
            != _parity_value(web, relative, True)
        ):
            lines.append(f"differs: {relative}")
    return lines


def _drop_tool_keys(tool: dict[str, Any]) -> None:
    """Remove each `LIB_ONLY_TOOL_KEYS` key from *tool*, looking in `ini_options` for pytest."""
    for table, key in LIB_ONLY_TOOL_KEYS:
        section = tool.get(table)
        if not isinstance(section, dict):
            continue
        section.pop(key, None)
        options = section.get("ini_options")
        if isinstance(options, dict):
            options.pop(key, None)


def _drop_dev_entries(dev: list[Any]) -> list[Any]:
    """*dev* without the `LIB_ONLY_DEV_GROUP` entries."""
    prefix = LIB_ONLY_DEV_GROUP[1]
    return [
        entry
        for entry in dev
        if entry != LIB_ONLY_DEV_GROUP[0]
        and not (isinstance(entry, str) and entry.startswith(str(prefix)))
    ]


def _python_tables(cell_dir: Path, lib: bool) -> dict[str, object] | None:
    """The compared `pyproject.toml` tables of one Python cell, allowances applied; None when the file is missing."""
    file = cell_dir / "pyproject.toml"
    if not file.is_file():
        return None
    data = tomllib.loads(file.read_text(encoding="utf-8"))
    tool: dict[str, Any] = data.get("tool", {})
    if lib:
        _drop_tool_keys(tool)
    ruff = tool.get("ruff")
    if isinstance(ruff, dict):
        if "project" not in data:
            ruff.pop("target-version", None)
        ignores = ruff.get("lint", {}).get("per-file-ignores")
        if isinstance(ignores, dict):
            for glob in PYTHON_TESTS_GLOBS[1:]:
                if glob in ignores:
                    ignores[PYTHON_TESTS_GLOBS[0]] = ignores.pop(glob)
    dev = data.get("dependency-groups", {}).get("dev")
    if lib and isinstance(dev, list):
        dev = _drop_dev_entries(dev)
    return {
        "tool.ruff": ruff,
        "tool.pyright": tool.get("pyright"),
        "tool.pytest": tool.get("pytest"),
        "dependency-groups.dev": dev,
    }


def _without_lib_bans(tables: dict[str, object]) -> dict[str, object]:
    """A copy of *tables* without the `LIB_MISSING_BANS` entries of the ruff `banned-api` table."""
    copied = copy.deepcopy(tables)
    ruff = copied["tool.ruff"]
    if isinstance(ruff, dict):
        banned = ruff.get("lint", {}).get("flake8-tidy-imports", {}).get("banned-api")
        if isinstance(banned, dict):
            for name in LIB_MISSING_BANS:
                banned.pop(name, None)
    return copied


def _python_tasks(cell_dir: Path) -> set[str] | None:
    """The task names in a cell's `tasks/python.yml`; None when the file is missing."""
    file = cell_dir / "tasks" / "python.yml"
    if not file.is_file():
        return None
    return set(YamlUtils.load(file.read_text(encoding="utf-8"))["tasks"])


def python_parity_cells(cells: dict[str, Path], *, tables: bool = True) -> list[str]:
    """Differences between each Python cell and `python-tool`, one line each, in cell order.

    Args:
        cells: Cell directory name to path; must hold `python-tool`.
        tables: False compares only the task names.

    Compares the task names of `tasks/python.yml` and the parsed `[tool.ruff]`,
    `[tool.pyright]`, `[tool.pytest]` and `dependency-groups.dev` tables. Allowed:
    the `PYTHON_TESTS_GLOBS` spelling, the ruff `target-version` of a root with no
    `[project]` table, and for `python-lib` the `LIB_ONLY_DEV_GROUP`, the
    `LIB_ONLY_TOOL_KEYS`, and the absence of the `LIB_MISSING_BANS`.
    """
    reference = cells[PYTHON_REFERENCE]
    ref_tasks = _python_tasks(reference)
    ref_tables = _python_tables(reference, False) if tables else None
    lines: list[str] = []
    for name, cell_dir in cells.items():
        if name == PYTHON_REFERENCE:
            continue
        tasks = _python_tasks(cell_dir)
        if tasks is None or ref_tasks is None:
            lines.append(f"{name}: tasks/python.yml missing")
        else:
            lines += [f"{name}: task {t} missing" for t in sorted(ref_tasks - tasks)]
            lines += [f"{name}: task {t} extra" for t in sorted(tasks - ref_tasks)]
        if not tables:
            continue
        found = _python_tables(cell_dir, name == "python-lib")
        if found is None or ref_tables is None:
            lines.append(f"{name}: pyproject.toml missing")
            continue
        expected = _without_lib_bans(ref_tables) if name == "python-lib" else ref_tables
        lines += [
            f"{name}: {key} differs" for key in found if found[key] != expected[key]
        ]
    return lines


def _parity_dirs(base: Path) -> tuple[Path, Path, dict[str, Path]]:
    """The `node-lib` cell, the web-app cell and the Python cells by name, beneath *base*."""

    def named(archetype: str) -> str:
        return next(c.name for c in CELLS if c.archetype == archetype)

    python = {c.name: base / c.name for c in CELLS if c.archetype.startswith("python-")}
    return base / named("node-lib"), base / named("python-web-app"), python


def snapshot_parity(root: Path = SNAPSHOTS) -> list[str]:
    """The differences `parity` reports, over what the snapshots in *root* hold.

    Compares the `SNAPSHOT_PARITY_FILES` and the Python task names, one line each.
    """
    lib_dir, web_dir, python = _parity_dirs(root)
    return [
        *parity_cells(lib_dir, web_dir, files=SNAPSHOT_PARITY_FILES),
        *python_parity_cells(python, tables=False),
    ]


def parity(out_root: Path) -> int:
    """Print the differences between the working `node-lib` and web-app cells, and between the Python cells; 1 on any."""
    lib_dir, web_dir, python = _parity_dirs(out_root / ref_dir(""))
    for cell_dir in (lib_dir, *python.values()):
        if not cell_dir.is_dir():
            print(
                f"missing cell: {cell_dir} (run task self:golden:render)",
                file=sys.stderr,
            )
            return 1
    lines = [*parity_cells(lib_dir, web_dir), *python_parity_cells(python)]
    print("\n".join(lines))
    return 1 if lines else 0


def main(argv: list[str]) -> int:
    """Run `render`, `validate`, `parity` or `snapshots` with the arguments it takes."""
    usage = (
        "usage: golden_matrix.py {render,validate} [REF] [--archetype NAME]"
        " | parity | snapshots"
    )
    cells = CELLS
    if argv[:1] in (["render"], ["validate"]) and "--archetype" in argv:
        at = argv.index("--archetype")
        name = "".join(argv[at + 1 : at + 2])
        cells = tuple(cell for cell in CELLS if cell.archetype == name)
        if not cells:
            known = ", ".join(cell.archetype for cell in CELLS)
            print(f"unknown archetype {name!r}; known: {known}", file=sys.stderr)
            return 2
        argv = [*argv[:at], *argv[at + 2 :]]
    commands = ("render", "validate", "parity", "snapshots")
    if not argv or argv[0] not in commands or len(argv) > 3:
        print(usage, file=sys.stderr)
        return 2
    if argv[0] == "snapshots":
        if len(argv) != 1:
            print(usage, file=sys.stderr)
            return 2
        write_snapshots()
        return 0
    if argv[0] == "parity":
        if len(argv) != 1:
            print(usage, file=sys.stderr)
            return 2
        return parity(GOLDENS)
    if len(argv) > 2:
        print(usage, file=sys.stderr)
        return 2
    ref = argv[1] if len(argv) == 2 else ""
    if argv[0] == "validate":
        return validate(ref, GOLDENS, cells)
    try:
        render(ref, GOLDENS, cells)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
