"""Render and validate every shipped archetype x flag cell of kiln's templates.

Usage: golden_matrix.py {render,validate} [REF]
       golden_matrix.py compare BASE [REF]
       golden_matrix.py ngkit CHECKOUT
       golden_matrix.py parity
       golden_matrix.py snapshots

Cells land in `.goldens/<ref_dir>/<cell name>/`, beneath the repository root.
`compare` diffs the kiln-owned files of every cell between two rendered refs.
`ngkit` diffs the rendered `node-lib` cell against ngkit's files at `NGKIT_REF`,
and leaves `before-ngkit/` and `after-kiln/` under `scratch/ngkit-review/` to read.
`parity` compares the working `node-lib` and web-app cells' shared files, and the
Python cells' task names and tool tables against `python-tool`.
`snapshots` renders every cell in process, with no subprocess and no network, and
replaces `tests/fixtures/snapshots/<cell name>/` with the files it leaves.
"""

from __future__ import annotations

import difflib
import json
import re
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
SNAPSHOT_UPDATE = "run task self:snapshots:update, then review and commit the snapshot diff"
LIB_ORIGIN = "https://github.com/rn-forge/golden-lib"
LIB_PACKAGES = ("golden-alpha", "golden-beta")
NGKIT_REF = "0c2cd2a"
NGKIT_FILES = (
    ".github/actions/setup/action.yml",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
    ".github/dependabot.yml",
    ".nx/workflows/agents.yaml",
    "sonar-project.properties",
)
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


@dataclass(frozen=True)
class Cell:
    """One archetype at one set of flags, at the default docs profile."""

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
    return subprocess.run(cmd, cwd=cwd, check=False).returncode == 0


def ref_dir(ref: str) -> str:
    """The directory name for *ref*; the current checkout is `working`."""
    return ref.replace("/", "-") if ref else "working"


def _require(cmd: list[str], cwd: Path) -> None:
    if not run(cmd, cwd):
        raise RuntimeError(f"failed in {cwd}: {' '.join(cmd)}")


def _takes_owner(kiln_cmd: list[str], cwd: Path) -> bool:
    """Whether this kiln's `new` has `--owner`: a ref from before S16.6.8 does not.

    It adapts to an older kiln command line, not an older repository, so it is
    not a migration. Removable once `task self:golden:compare` no longer
    compares against a ref without `kiln new --owner`.
    """
    done = subprocess.run(
        [*kiln_cmd, "new", "--help"], cwd=cwd, capture_output=True, text=True
    )
    return "--owner" in done.stdout + done.stderr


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
    new = [*kiln_cmd, "new", built.name, "--archetype", cell.archetype]
    if _takes_owner(kiln_cmd, dest.parent):
        new += ["--owner", "rn-forge"]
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


def render(ref: str, out_root: Path) -> list[Path]:
    """Render every cell of *ref* (the working tree when empty) beneath *out_root*.

    Raises:
        RuntimeError: A step failed.
    """
    target = out_root / ref_dir(ref)
    if not ref:
        return _render_all(target, ["uv", "run", "--project", str(ROOT), "kiln"])
    temp = Path(tempfile.mkdtemp(prefix="kiln-golden-"))
    worktree = temp / "tree"
    try:
        _require(["git", "worktree", "add", "--detach", str(worktree), ref], ROOT)
        try:
            _require(["uv", "sync"], worktree)
            return _render_all(
                target, ["uv", "run", "--project", str(worktree), "kiln"]
            )
        finally:
            run(["git", "worktree", "remove", "--force", str(worktree)], ROOT)
    finally:
        shutil.rmtree(temp, ignore_errors=True)


def _render_all(target: Path, kiln_cmd: list[str]) -> list[Path]:
    paths: list[Path] = []
    for cell in CELLS:
        render_cell(cell, target / cell.name, kiln_cmd)
        paths.append(target / cell.name)
    return paths


def _check(cell_dir: Path) -> tuple[bool, bool, bool]:
    if not cell_dir.is_dir():
        return False, False, False
    # `-t` stops a cell with no Taskfile from running an ancestor's.
    task = ["task", "-t", "Taskfile.yml"]
    synced = run([*task, "setup"], cell_dir) and run([*task, "validate"], cell_dir)
    return synced, run(["actionlint"], cell_dir), run([*task, "docs:build"], cell_dir)


def validate(ref: str, out_root: Path) -> int:
    """Validate every rendered cell of *ref*, print one table, and return 1 on any failure."""
    target = out_root / ref_dir(ref)
    mark = {True: "PASS", False: "FAIL"}
    rows: list[tuple[str, ...]] = [
        ("cell", "setup+validate", "actionlint", "docs", "result")
    ]
    failed = False
    for cell in CELLS:
        results = _check(target / cell.name)
        failed = failed or not all(results)
        rows.append((cell.name, *(mark[r] for r in results), mark[all(results)]))
    widths = [max(len(row[i]) for row in rows) for i in range(5)]
    for row in rows:
        print(" | ".join(text.ljust(width) for text, width in zip(row, widths)))
    return 1 if failed else 0


def normalize(text: str, name: str, target: str) -> str:
    """Rename *name* (and its module form) to *target*, and blank provenance versions.

    A cell's name can equal its archetype (`python-app`), so *name* is mapped
    directly onto *target* rather than through a placeholder.
    """
    text = text.replace(name, target)
    text = text.replace(name.replace("-", "_"), target.replace("-", "_"))
    return re.sub(r"\b(Generated|Seeded) by kiln \S+", r"\1 by kiln <version>", text)


Owned = tuple[str, str | None, str | None]


def _owned(root: Path, name: str, target: str) -> dict[str, Owned]:
    """The `managed` and `block` entries of *root*'s state.json, keyed by normalized entry key.

    Each value is `(path, begin_marker, end_marker)`. No state.json gives `{}`.
    """
    state = root / ".rn-forge" / "kiln" / "state.json"
    if not state.is_file():
        return {}
    data = json.loads(state.read_text(encoding="utf-8"))
    entries: dict[str, dict[str, str | None]] = data["entries"]
    return {
        normalize(key, name, target): (
            entry["path"] or "",
            entry.get("begin_marker"),
            entry.get("end_marker"),
        )
        for key, entry in entries.items()
        if entry["kind"] in ("managed", "block")
    }


def _owned_text(root: Path, path: str, begin: str | None, end: str | None) -> str:
    """The owned text of *path*: the whole file, or a block's marked lines inclusive."""
    missing = f"<missing: {path}>"
    file = root / path
    if not file.is_file():
        return missing
    text = file.read_text(encoding="utf-8")
    if begin is None or end is None:
        return text
    lines = text.splitlines()
    if begin not in lines:
        return missing
    first = lines.index(begin)
    if end not in lines[first:]:
        return missing
    last = first + lines[first:].index(end)
    return "\n".join(lines[first : last + 1]) + "\n"


def compare_cell(ref_dir: Path, base_dir: Path, name: str) -> list[str]:
    """Differences between a cell's kiln-owned files at two refs, one line each, sorted."""
    for cell_dir in (base_dir, ref_dir):
        if not (cell_dir / ".rn-forge" / "kiln" / "state.json").is_file():
            return [f"missing cell: {cell_dir}"]
    base = _owned(base_dir, name, name)
    ref = _owned(ref_dir, name, name)
    groups: dict[str, list[str]] = {}
    for key in base.keys() - ref.keys():
        groups[f"only in base: {key}"] = []
    for key in ref.keys() - base.keys():
        groups[f"only in ref: {key}"] = []
    for key in base.keys() & ref.keys():
        old = normalize(_owned_text(base_dir, *base[key]), name, name)
        new = normalize(_owned_text(ref_dir, *ref[key]), name, name)
        if old != new:
            groups[f"differs: {key}"] = list(
                difflib.unified_diff(
                    old.splitlines(),
                    new.splitlines(),
                    fromfile=f"base/{key}",
                    tofile=f"ref/{key}",
                    lineterm="",
                )
            )
    return [line for head in sorted(groups) for line in (head, *groups[head])]


def compare(base: str, ref: str, out_root: Path) -> int:
    """Diff every cell of *base* against *ref*, print one table, and return 1 on any difference."""
    base_target = out_root / ref_dir(base)
    ref_target = out_root / ref_dir(ref)
    mark = {True: "PASS", False: "FAIL"}
    rows: list[tuple[str, ...]] = [("cell", "result")]
    failed = False
    for cell in CELLS:
        lines = compare_cell(ref_target / cell.name, base_target / cell.name, cell.name)
        print("\n".join(lines))
        failed = failed or bool(lines)
        rows.append((cell.name, mark[not lines]))
    widths = [max(len(row[i]) for row in rows) for i in range(2)]
    for row in rows:
        print(" | ".join(text.ljust(width) for text, width in zip(row, widths)))
    return 1 if failed else 0


def _ngkit_text(checkout: Path, relative: str, ref: str) -> str:
    """The content of *relative* at *ref* in *checkout*.

    Raises:
        RuntimeError: The file is missing at *ref*.
    """
    shown = subprocess.run(
        ["git", "-C", str(checkout), "show", f"{ref}:{relative}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if shown.returncode != 0:
        raise RuntimeError(f"{relative} is not at {ref} in {checkout}")
    return shown.stdout


def ngkit_diff(checkout: Path, cell_dir: Path, ref: str = NGKIT_REF) -> list[str]:
    """Unified diffs of ngkit's files at *ref* against the same paths in *cell_dir*.

    Raises:
        RuntimeError: A file is missing at *ref* in *checkout*.
    """
    lines: list[str] = []
    for relative in NGKIT_FILES:
        file = cell_dir / relative
        rendered = file.read_text(encoding="utf-8") if file.is_file() else ""
        lines += difflib.unified_diff(
            _ngkit_text(checkout, relative, ref).splitlines(),
            rendered.splitlines(),
            fromfile=f"ngkit/{relative}",
            tofile=f"kiln/{relative}",
            lineterm="",
        )
    return lines


def ngkit_review(
    checkout: Path, cell_dir: Path, review_dir: Path, ref: str = NGKIT_REF
) -> None:
    """Write each ngkit file at *ref* and the cell's copy to `before-ngkit/` and `after-kiln/`.

    Replaces *review_dir*. A file the cell lacks is written empty.

    Raises:
        RuntimeError: A file is missing at *ref* in *checkout*.
    """
    if review_dir.exists():
        _remove(review_dir)
    for relative in NGKIT_FILES:
        before = review_dir / "before-ngkit" / relative
        after = review_dir / "after-kiln" / relative
        before.parent.mkdir(parents=True, exist_ok=True)
        after.parent.mkdir(parents=True, exist_ok=True)
        before.write_text(_ngkit_text(checkout, relative, ref), encoding="utf-8")
        file = cell_dir / relative
        after.write_text(
            file.read_text(encoding="utf-8") if file.is_file() else "",
            encoding="utf-8",
        )


def ngkit(checkout: Path, out_root: Path) -> int:
    """Render the `node-lib` cell and write its diff against *checkout* to `ngkit.diff`.

    Returns 1 when a step failed.
    """
    cell = next(c for c in CELLS if c.archetype == "node-lib")
    dest = out_root / ref_dir("") / cell.name
    try:
        render_cell(cell, dest, ["uv", "run", "--project", str(ROOT), "kiln"])
        lines = ngkit_diff(checkout, dest)
        review = out_root / "scratch" / "ngkit-review"
        ngkit_review(checkout, dest, review)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "ngkit.diff").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{sum(line.startswith('@@') for line in lines)} hunks in ngkit.diff")
    print(f"before-ngkit/ and after-kiln/ in {review}")
    return 0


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
    from rn_forge.kiln.config import KilnConfig
    from rn_forge.kiln.modules.core import cycle, kiln_ref
    from rn_forge.kiln.modules.core.config import catalog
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
            resolution = resolve_config(
                workspace.name,
                archetype=cell.archetype,
                docs="mkdocs",
                backend=options.get("backend"),
                frontend=options.get("frontend"),
                module=None,
                config=None,
                owner="rn-forge",
                allow_untested=False,
            )
        resolved = resolution.config
        bare = python_scaffold.without_members(resolved)
        catalog.write(workspace, bare)
        instructions_scaffold.scaffold(workspace, bare)
        scaffold_adr_index(workspace, bare)
        cycle.apply(workspace, provenance=resolution.provenance_metadata(), starters="")
        bans.reconcile(workspace, KilnConfig.load(workspace))
        if resolved.docs_profile == "mkdocs":
            packages = (
                KilnConfig.load(workspace).packages if resolved.is_workspace else ()
            )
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


def _parity_value(path: Path, relative: str, web: bool) -> object:
    """The comparable form of one parity file: parsed for `.json`, `.yaml` and `.yml`, else its bytes."""
    data = path.read_bytes()
    try:
        if relative.endswith(".json"):
            value = json.loads(data)
            if web and relative == "package.json":
                # The one allowance: the web side's dependencies entry, nothing else.
                value["dependencies"].pop(WEB_ONLY_DEPENDENCY, None)
            if relative == "package.json":
                value.pop("name", None)
            return value
        if relative.endswith((".yaml", ".yml")):
            value = YamlUtils.load(data.decode("utf-8"))
            if not web and relative == "tasks/node.yml":
                for name in LIB_ONLY_TASKS:
                    value["tasks"].pop(name, None)
            return value
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    if web and relative == ".gitignore":
        return _without_groups(data.decode("utf-8")).encode("utf-8")
    return data


def _package_name_ok(path: Path) -> bool:
    """False when *path* is a `package.json` whose `name` is not `@<directory name>/source`."""
    try:
        name = json.loads(path.read_bytes()).get("name")
    except (OSError, ValueError, AttributeError):
        return True
    if name is None:
        return True
    return name == f"@{path.parent.name.replace('=', '-')}/source"


def parity_cells(lib_dir: Path, web_dir: Path) -> list[str]:
    """Differences between the `PARITY_FILES` of two cells, one line each, in file order.

    `.json`, `.yaml` and `.yml` files compare parsed, the rest as bytes. The web
    side's `package.json` may carry `@rn-forge/ng` under `dependencies`, and its
    `.gitignore` the `WEB_ONLY_GITIGNORE_GROUPS`; the lib side's `tasks/node.yml`
    may carry the `LIB_ONLY_TASKS`. A `package.json` `name` is left out of the
    comparison but must be `@<directory name>/source`, with `=` read as `-`.
    """
    lines: list[str] = []
    for relative in PARITY_FILES:
        lib, web = lib_dir / relative, web_dir / relative
        if relative == "package.json":
            for side, path in (("lib", lib), ("web", web)):
                if not _package_name_ok(path):
                    lines.append(f"differs: package.json name ({side})")
        if not lib.is_file():
            lines.append(f"missing in lib: {relative}")
        if not web.is_file():
            lines.append(f"missing in web: {relative}")
        if lib.is_file() and web.is_file():
            if _parity_value(lib, relative, False) != _parity_value(web, relative, True):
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


def _python_tasks(cell_dir: Path) -> set[str] | None:
    """The task names in a cell's `tasks/python.yml`; None when the file is missing."""
    file = cell_dir / "tasks" / "python.yml"
    if not file.is_file():
        return None
    return set(YamlUtils.load(file.read_text(encoding="utf-8"))["tasks"])


def python_parity_cells(cells: dict[str, Path]) -> list[str]:
    """Differences between each Python cell and `python-tool`, one line each, in cell order.

    Args:
        cells: Cell directory name to path; must hold `python-tool`.

    Compares the task names of `tasks/python.yml` and the parsed `[tool.ruff]`,
    `[tool.pyright]`, `[tool.pytest]` and `dependency-groups.dev` tables. Allowed:
    the `PYTHON_TESTS_GLOBS` spelling, and for `python-lib` the `LIB_ONLY_DEV_GROUP`
    and `LIB_ONLY_TOOL_KEYS`.
    """
    reference = cells[PYTHON_REFERENCE]
    ref_tasks = _python_tasks(reference)
    ref_tables = _python_tables(reference, False)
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
        tables = _python_tables(cell_dir, name == "python-lib")
        if tables is None or ref_tables is None:
            lines.append(f"{name}: pyproject.toml missing")
            continue
        lines += [f"{name}: {key} differs" for key in tables if tables[key] != ref_tables[key]]
    return lines


def parity(out_root: Path) -> int:
    """Print the differences between the working `node-lib` and web-app cells, and between the Python cells; 1 on any."""
    def named(archetype: str) -> str:
        return next(c.name for c in CELLS if c.archetype == archetype)

    working = out_root / ref_dir("")
    python = {c.name: working / c.name for c in CELLS if c.archetype.startswith("python-")}
    lib_dir, web_dir = working / named("node-lib"), working / named("python-web-app")
    for cell_dir in (lib_dir, *python.values()):
        if not cell_dir.is_dir():
            print(f"missing cell: {cell_dir} (run task self:golden:render)", file=sys.stderr)
            return 1
    lines = [*parity_cells(lib_dir, web_dir), *python_parity_cells(python)]
    print("\n".join(lines))
    return 1 if lines else 0


def main(argv: list[str]) -> int:
    """Run `render`, `validate`, `compare`, `ngkit`, `parity` or `snapshots` with the refs it takes."""
    usage = (
        "usage: golden_matrix.py {render,validate} [REF] | compare BASE [REF]"
        " | ngkit CHECKOUT | parity | snapshots"
    )
    commands = ("render", "validate", "compare", "ngkit", "parity", "snapshots")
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
    if argv[0] == "ngkit":
        if len(argv) != 2 or not argv[1]:
            print(usage, file=sys.stderr)
            return 2
        return ngkit(Path(argv[1]).resolve(), GOLDENS)
    if argv[0] == "compare":
        if len(argv) < 2 or not argv[1] or len(argv) > 3:
            print(usage, file=sys.stderr)
            return 2
        return compare(argv[1], argv[2] if len(argv) == 3 else "", GOLDENS)
    if len(argv) > 2:
        print(usage, file=sys.stderr)
        return 2
    ref = argv[1] if len(argv) == 2 else ""
    if argv[0] == "validate":
        return validate(ref, GOLDENS)
    try:
        render(ref, GOLDENS)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
