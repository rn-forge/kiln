"""Shared helpers for the check tests.

A check reads a repo, so every test needs a repo: the smallest tree that
carries a valid `.rn-forge/kiln/config.toml` and whatever the rule under test
looks at.
"""

from __future__ import annotations

import ast
import fcntl
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import pytest
import typer
import typer.main
from rn_forge.commons.findings import Finding
from rn_forge.commons.generation import Action
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

if TYPE_CHECKING:
    from rn_forge.kiln.config import KilnConfig

CONFIG = """
schema_version = 1

[repository]
name = "{name}"
owner = "rn-forge"
archetype = "{archetype}"

[docs]
{docs_extra}{ci}"""

LIB_PACKAGES = ["packages/alpha", "packages/beta"]
"""The member packages a `python-lib` test config lists."""

MISSING_REQUIRED = """
[project]
name = "example"
version = "0.1.0"
dependencies = []
"""
"""A `pyproject.toml` that lacks the dependency `rn-forge-commons`."""


def write_config(
    root: Path,
    archetype: str = ArchetypeName.PYTHON_APP,
    *,
    docs_extra: str = "",
    name: str = "example",
    release: str | None = None,
    sonar: bool | None = None,
    frontend: str | None = None,
    backend: str | None = None,
    packages: list[str] | None = None,
    tail: str = "",
) -> Path:
    """Write a kiln config under *root* and return *root*.

    `docs_extra` goes inside `[docs]`; `tail` goes after every table.
    """
    ci = ""
    if sonar is not None:
        ci += f"sonar = {str(sonar).lower()}\n"
    if release is not None:
        ci += f'release = "{release}"\n'
    if ci:
        ci = "\n[ci]\n" + ci
    text = CONFIG.format(
        name=name,
        archetype=archetype,
        docs_extra=f"{docs_extra}\n" if docs_extra else "",
        ci=ci,
    )
    fields = {
        "backend": backend and json.dumps(backend),
        "frontend": frontend and json.dumps(frontend),
        "packages": None if packages is None else json.dumps(packages),
    }
    lines = [f"{key} = {value}" for key, value in fields.items() if value is not None]
    if lines:
        text += "\n[archetype]\n" + "\n".join(lines) + "\n"
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(text + tail, encoding="utf-8")
    return root


def canonical_config(root: Path) -> Path:
    """Re-render *root*'s kiln config as kiln writes it, and return *root*."""
    from rn_forge.kiln.config import KilnConfig
    from rn_forge.kiln.composition import catalog

    catalog.write(root, load_config(root))
    return root


@pytest.fixture
def repo(tmp_path: Path):
    """Build a repo root with a kiln config, and return its path.

    `at` puts the repo in a subdirectory of the test's temporary directory;
    every keyword that `write_config` does not take is a file to write
    (`__` stands for `/`).
    """

    def build(
        archetype: str = ArchetypeName.PYTHON_APP,
        *,
        at: str = "",
        release: str | None = None,
        sonar: bool | None = None,
        frontend: str | None = None,
        backend: str | None = None,
        packages: list[str] | None = None,
        tail: str = "",
        docs_extra: str = "",
        name: str = "example",
        **files: str,
    ) -> Path:
        root = tmp_path / at if at else tmp_path
        write_config(
            root,
            archetype,
            docs_extra=docs_extra,
            name=name,
            release=release,
            sonar=sonar,
            frontend=frontend,
            backend=backend,
            packages=packages,
            tail=tail,
        )
        for relative, content in files.items():
            path = root / relative.replace("__", "/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return root

    return build


@pytest.fixture
def write_state(tmp_path: Path):
    """Write a `state.json` with the given entries."""

    def build(entries: dict[str, object], schema_version: str = "1") -> Path:
        path = tmp_path / ".rn-forge" / "kiln" / "state.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "schema_version": schema_version,
                    "metadata": {"kiln_version": "test", "config_hash": "0"},
                    "entries": entries,
                }
            ),
            encoding="utf-8",
        )
        return path

    return build


# The flags `kiln new` needs for an archetype beyond `--archetype` and `--docs`.
FLAGS: dict[str, dict[str, object]] = {
    ArchetypeName.PYTHON_WEB_API: {"backend": "fastapi", "allow_untested": True},
    ArchetypeName.PYTHON_WEB_APP: {"backend": "fastapi", "frontend": "angular"},
}


# The archetypes whose `kiln new` runs a slow Nx workspace build; one copy is
# built per test run and shared by every xdist worker.
SHARED_ARCHETYPES = (ArchetypeName.NODE_LIB, ArchetypeName.PYTHON_WEB_APP)


@pytest.fixture(scope="session")
def shared_build(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> Callable[[str, Callable[[Path], None]], Path]:
    """Return `(name, build) -> Path`: builds `name` once per test run, across
    xdist workers, and returns its directory; the result is read-only.
    """

    def run(name: str, build: Callable[[Path], None]) -> Path:
        if name in SHARED_ARCHETYPES:
            current = os.environ["PYTEST_CURRENT_TEST"].rsplit(" ", 1)[0]
            item = next(i for i in request.session.items if i.nodeid == current)
            if item.get_closest_marker("slow") is None:
                pytest.fail("Mark this test `slow`: it waits for a shared Node build.")
        if name in SHARED_ARCHETYPES and offline():
            pytest.skip(UNREACHABLE)
        base = tmp_path_factory.getbasetemp()
        if os.environ.get("PYTEST_XDIST_WORKER"):
            base = base.parent
        shared = base / "shared"
        shared.mkdir(parents=True, exist_ok=True)
        target = shared / name
        marker = shared / f"{name}.done"
        with (shared / f"{name}.lock").open("w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            if not marker.exists():
                shutil.rmtree(target, ignore_errors=True)
                target.mkdir()
                build(target)
                marker.touch()
        return target

    return run


def _render(parent: Path, archetype: str) -> Path:
    """Run `kiln new` for `archetype` in `parent` and return the new root."""
    from rn_forge.kiln.commands.generate import generate_package
    from rn_forge.kiln.composition import cycle

    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(parent)
        if archetype in SHARED_ARCHETYPES:
            # the build is shared across tests, so it never sees one test's guard
            for name in set(os.environ) - set(SESSION_ENV):
                patch.delenv(name)
            for name, value in SESSION_ENV.items():
                patch.setenv(name, value)
        new_repo(
            Path(archetype),
            archetype=archetype,
            yes=True,
            **FLAGS.get(archetype, {}),
        )
    root = parent / archetype
    if archetype == ArchetypeName.PYTHON_LIB:
        for args in (
            ("init", "-q"),
            ("remote", "add", "origin", "https://github.com/rn-forge/python-lib"),
        ):
            subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
        for package in ("lib-alpha", "lib-beta"):
            generate_package(package, path=root)
        # generate_package writes a bare skeleton, so the library's
        # packages carry their starter.
        cycle.apply(root, starters="packages/")
    return root


@pytest.fixture(scope="session")
def rendered(
    tmp_path_factory: pytest.TempPathFactory,
    shared_build: Callable[[str, Callable[[Path], None]], Path],
) -> Callable[[str], Path]:
    """Return `(archetype) -> Path` to a repository `kiln new` rendered once.

    The result is read-only; a test that changes it copies it first.
    """
    cache: dict[str, Path] = {}

    def build(archetype: str) -> Path:
        if archetype in cache:
            return cache[archetype]
        if archetype in SHARED_ARCHETYPES:
            if offline():
                pytest.skip(UNREACHABLE)
            root = (
                shared_build(archetype, lambda parent: _render(parent, archetype))
                / archetype
            )
        else:
            root = _render(tmp_path_factory.mktemp(archetype), archetype)
        cache[archetype] = root
        return root

    return build


def render_in_process(archetype: str, root: Path) -> Path:
    """Write *archetype*'s files under *root* as the snapshots render them, with
    no subprocess, install or Nx build; return *root*.
    """
    # Only test modules may load a script by path.
    from tests.scripts.test_golden_matrix import _load

    matrix = _load()
    cell = next(cell for cell in matrix.CELLS if cell.archetype == archetype)
    for relative, data in matrix.snapshot_files(cell).items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return root


def new_repo(directory: Path, **kwargs: Any) -> None:
    """`new` with `owner="rn-forge"` unless the call gives one.

    The owner is required; a test about the owner itself calls
    `new` directly.
    """
    from rn_forge.kiln.commands.new import new

    kwargs.setdefault("owner", "rn-forge")
    new(directory, **kwargs)


@pytest.fixture(scope="session")
def kiln_remote(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, str]:
    """A local bare repository with one commit on `feature/v1`, tagged `v0.0.1`.

    Returns its `file://` URL and the commit's SHA.
    """
    base = tmp_path_factory.mktemp("kiln-remote")
    work = base / "work"
    work.mkdir()
    git(work, "init", "-q", "-b", "feature/v1")
    git(work, "commit", "-q", "--allow-empty", "-m", "initial")
    git(work, "tag", "v0.0.1")
    bare = base / "kiln.git"
    git(base, "clone", "-q", "--bare", str(work), str(bare))
    return bare.as_uri(), git(work, "rev-parse", "HEAD")


@pytest.fixture(scope="session")
def kiln_remote_sha(kiln_remote: tuple[str, str]) -> str:
    """The commit `feature/v1` and `v0.0.1` name in the local kiln remote."""
    return kiln_remote[1]


@pytest.fixture(autouse=True)
def _local_kiln_remote(
    kiln_remote: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Point `kiln_ref.REMOTE` at the local remote, so no test reaches the network."""
    from rn_forge.kiln.modules.core import kiln_ref

    monkeypatch.setattr(kiln_ref, "REMOTE", kiln_remote[0])


@pytest.fixture(autouse=True)
def _cli_context() -> Iterator[typer.Context]:
    """Push a root typer context, so a command called directly can read `CliOptions`.

    Restores the console's output mode, which `--json` sets for the whole process.
    """
    from rn_forge.commons.runtime.console import console
    from rn_forge.kiln.main import app

    mode = console.mode
    with typer.Context(typer.main.get_command(app)) as ctx:
        yield ctx
    console.set_mode(mode)


SESSION_ENV: dict[str, str] = {}
"""The environment as the session starts, after the shell's leaks are removed and before any test's network guard."""

UNREACHABLE = "network unreachable"
PROXY_VARIABLES = ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")
BLOCKED = "network blocked in tests; mark the test network"


def offline() -> bool:
    """Whether this run is offline: `KILN_TEST_OFFLINE` is set to `1`."""
    return os.environ.get("KILN_TEST_OFFLINE") == "1"


def _probe_address() -> tuple[str, int]:
    """The host and port of the proxy, or of PyPI when no proxy is set."""
    host, port = "pypi.org", 443
    for name in PROXY_VARIABLES:
        value = os.environ.get(name)
        if value:
            parts = urlsplit(value if "//" in value else f"//{value}")
            host, port = parts.hostname or host, parts.port or 3128
            break
    return host, port


def _reachable() -> bool:
    """Whether a TCP connect to `_probe_address()` succeeds in three tries."""
    address = _probe_address()
    for attempt in range(3):
        if attempt:
            time.sleep(1)
        try:
            socket.create_connection(address, timeout=2).close()
        except OSError:
            continue
        return True
    return False


def pytest_configure(config: pytest.Config) -> None:
    """Decide offline mode once, on the controller; xdist workers inherit it.

    With `CI` set, an unreachable network is a usage error unless
    `KILN_TEST_OFFLINE` is already set.
    """
    if hasattr(config, "workerinput") or "KILN_TEST_OFFLINE" in os.environ:
        return
    if _reachable():
        return
    if os.environ.get("CI"):
        host, port = _probe_address()
        raise pytest.UsageError(
            f"{UNREACHABLE}: tried {host}:{port}. CI may not skip the network "
            "tests; set KILN_TEST_OFFLINE=1 to skip them on purpose."
        )
    os.environ["KILN_TEST_OFFLINE"] = "1"


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Mark a test that builds a shared archetype `network` and `slow`; in offline
    mode, skip the `network` tests.
    """
    builds = {"rendered", "rendered_copy", "shared_build"}
    for item in items:
        params = getattr(getattr(item, "callspec", None), "params", {})
        if builds & set(getattr(item, "fixturenames", ())) and (
            any(
                value in SHARED_ARCHETYPES
                for value in params.values()
                if isinstance(value, str)
            )
        ):
            item.add_marker(pytest.mark.network)
            item.add_marker(pytest.mark.slow)
    if not offline():
        return
    skip = pytest.mark.skip(reason=UNREACHABLE)
    for item in items:
        if "network" in item.keywords:
            item.add_marker(skip)


def _is_local(host: object) -> bool:
    if isinstance(host, bytes):
        host = host.decode()
    if not isinstance(host, str) or host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.split("%")[0]).is_loopback
    except ValueError:
        return False


@pytest.fixture(autouse=True)
def _no_network(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep a test off the network unless it is marked `network`.

    Always points every proxy at a closed local port and asks uv and git not to
    go online; in offline mode, also refuses any non-loopback connection.
    """
    if request.node.get_closest_marker("network"):
        return
    proxy = "http://127.0.0.1:9"
    for name in (*PROXY_VARIABLES, "HTTP_PROXY", "http_proxy"):
        monkeypatch.setenv(name, proxy)
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.setenv(name, "localhost,127.0.0.1")
    monkeypatch.setenv("UV_OFFLINE", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    if not offline():
        return

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise OSError(BLOCKED)

    real_getaddrinfo = socket.getaddrinfo
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if not _is_local(host):
            refuse()
        return real_getaddrinfo(host, *args, **kwargs)

    def connect(self: socket.socket, address: Any) -> Any:
        if isinstance(address, tuple) and not _is_local(address[0]):
            refuse()
        return real_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> Any:
        if isinstance(address, tuple) and not _is_local(address[0]):
            refuse()
        return real_connect_ex(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)


@pytest.fixture(autouse=True, scope="session")
def _no_shell_leaks(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """A developer's shell sets `VIRTUAL_ENV`, Nx sets `NX_WORKSPACE_ROOT_PATH` and CI
    sets `UV_LOCKED=1` for kiln's own lock; a subprocess test, and a shared build
    that restores `SESSION_ENV`, must inherit none of them, and tests that run
    `task setup` in a repository they just wrote have no `uv.lock` yet. Nor
    `COVERAGE_FILE`, which CI's `ci:test` sets for the outer run: a nested
    `coverage combine` would look for its data under that name.

    `UV_CACHE_DIR` is made absolute so that every generated repository shares one
    cache instead of filling a `.uv-cache` of its own.

    `KILN_SKIP_PRUNE` is set because every run has one absolute cache: the `uv run`
    around pytest holds that cache's lock, and a nested `task sync` would wait on it
    to prune until uv times out.

    A nested pytest gets a temp root of its own, so that on exit it does not
    delete earlier runs' trees from the user's shared one, which takes minutes.
    `NX_DAEMON=false` stops a test leaving an Nx daemon running after it.

    Session-scoped with its own MonkeyPatch, so a test's `monkeypatch.undo()`
    cannot bring a variable back.
    """
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("VIRTUAL_ENV", raising=False)
        patch.delenv("NX_WORKSPACE_ROOT_PATH", raising=False)
        patch.delenv("UV_LOCKED", raising=False)
        patch.delenv("COVERAGE_FILE", raising=False)
        patch.setenv("KILN_SKIP_PRUNE", "1")
        cache = os.environ.get("UV_CACHE_DIR") or ".uv-cache"
        patch.setenv("UV_CACHE_DIR", str(Path(__file__).parents[1] / cache))
        # `mktemp` resolves this session's base temp before the variable moves it.
        nested = tmp_path_factory.mktemp("nested-temproot")
        patch.setenv("PYTEST_DEBUG_TEMPROOT", str(nested))
        patch.setenv("NX_DAEMON", "false")
        SESSION_ENV.update(os.environ)
        yield


class _Requires(list):
    """The marks for `requires`, usable as a decorator, `marks=` or `pytestmark`."""

    def __call__(self, func):
        for mark in self:
            func = mark(func)
        return func


def requires(*tools: str) -> _Requires:
    """Mark a test as needing live tools.

    Where a tool is absent, the test is skipped, or fails when `CI` is set.
    """
    marks = _Requires()
    for tool in tools:
        marker = tool if tool in ("task", "pnpm") else "tool"
        marks.append(getattr(pytest.mark, f"requires_{marker}"))
        absent = shutil.which(tool) is None
        if absent and os.environ.get("CI"):
            marks.append(pytest.mark.missing_tool(tool))
        else:
            marks.append(pytest.mark.skipif(absent, reason=f"{tool} is not on PATH"))
    return marks


def pytest_runtest_setup(item: pytest.Item) -> None:
    """Fail a test marked `missing_tool`."""
    mark = item.get_closest_marker("missing_tool")
    if mark:
        pytest.fail(f"{mark.args[0]} is not on PATH, and a test may not skip in CI")


IGNORE = shutil.ignore_patterns(
    ".venv",
    ".uv-cache",
    ".ruff_cache",
    ".import_linter_cache",
    ".pytest_cache",
    ".docs-site",
    ".git",
    "__pycache__",
    "node_modules",
)
"""What a copy of a rendered golden leaves behind; `node_modules` alone takes
over a minute to copy."""


@pytest.fixture
def rendered_copy(
    tmp_path: Path, rendered: Callable[[str], Path]
) -> Callable[..., Path]:
    """Return `(archetype, name="repo") -> Path`: a writable copy of the
    rendered *archetype* at `tmp_path / name`.
    """

    def copy(archetype: str, name: str = "repo") -> Path:
        root = tmp_path / name
        shutil.copytree(rendered(archetype), root, ignore=IGNORE)
        return root

    return copy


def git(cwd: Path, *args: str) -> str:
    """Run `git` in *cwd* as a throwaway committer; return its stripped stdout."""
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def snapshot(*roots: Path) -> dict[str, bytes]:
    """Every file under *roots*, by absolute path, with its bytes."""
    return {
        str(path): path.read_bytes()
        for root in roots
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def actions(root: Path, tmp_path: Path) -> dict[str, Action]:
    """The action `cycle.plan` takes for each key of *root*."""
    from rn_forge.kiln.composition import cycle

    return {change.key: change.action for change in cycle.plan(root).changes}


def run_check(name: str, root: Path) -> list[Finding]:
    """Run the registered check *name* over *root*; an unregistered one raises."""
    from rn_forge.kiln import checks
    from rn_forge.kiln.config import KilnConfig

    registered = {check.name: check for check in checks.CHECKS}
    return registered[name].run(load_config(root), root)


def module_findings(module: str, config: KilnConfig, root: Path) -> list[Finding]:
    """Stand in for the removed `Module.checks()`: every registered check of *module*."""
    from rn_forge.kiln import checks

    return [
        finding
        for entry in checks.CHECKS
        if entry.module == module
        for finding in entry.run(config, root)
    ]


SRC = Path(__file__).resolve().parents[1] / "src" / "rn_forge" / "kiln"


def oversized(
    *directories: str, max_lines: int | None = None, max_function: int = 60
) -> list[str]:
    """Every file over *max_lines* and function over *max_function* lines under SRC's *directories*."""
    found: list[str] = []
    for directory in directories:
        for path in sorted((SRC / directory).rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            label = path.relative_to(SRC).as_posix()
            if max_lines is not None and len(text.splitlines()) > max_lines:
                found.append(f"{label} ({len(text.splitlines())} lines)")
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    length = (node.end_lineno or node.lineno) - node.lineno + 1
                    if length > max_function:
                        found.append(f"{label}:{node.lineno} {node.name} ({length})")
    return found


INSTALLED_COMMIT = "0123456789abcdef0123456789abcdef01234567"
"""The commit `fake_install` records as the active install."""


@pytest.fixture
def fake_install(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Callable[..., Path]:
    """Make the running kiln look installed under `$RNF_HOME`; returns the version directory."""

    def install(commit: str = INSTALLED_COMMIT, *, active: bool = True) -> Path:
        home = tmp_path / "home"
        monkeypatch.setenv("RNF_HOME", str(home))
        product = home / "kiln"
        version = product / "versions" / commit[:12]
        (version / "tool").mkdir(parents=True)
        if active:
            (product / "current").symlink_to(Path("versions") / commit[:12])
        (product / "state.json").write_text(
            json.dumps(
                {
                    "version": "0.1.0",
                    "ref": "feature/v1",
                    "commit": commit,
                    "schema_version": 1,
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr("sys.prefix", str(version / "tool"))
        return version

    return install


@pytest.fixture
def changed_site_dir() -> Iterator[str]:
    """`docs.site_dir`'s default, changed for the test and restored after it."""
    from rn_forge.kiln.config import ConfigDocument
    from rn_forge.kiln.modules.docs.config import DocsConfig

    field = DocsConfig.model_fields["site_dir"]
    original = field.default
    try:
        field.default = ".site-next"
        DocsConfig.model_rebuild(force=True)
        ConfigDocument.model_rebuild(force=True)
        yield ".site-next"
    finally:
        field.default = original
        DocsConfig.model_rebuild(force=True)
        ConfigDocument.model_rebuild(force=True)
