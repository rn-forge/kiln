"""The apply cycle: kiln's config and modules, handed to tooling's generation engine.

Every artifact is rendered and classified before anything is written; the
engine then stages, backs up and swaps them in, and writes `state.json` last.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from rn_forge.commons import generation
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.documents import ConfigFormat, DocumentUtils, JsonUtils
from rn_forge.commons.fs.hashing import ContentHash
from rn_forge.commons.fs.paths import PathUtils
from rn_forge.commons.fs.state import StateStore
from rn_forge.commons.generation import (
    BLOCKING_ACTIONS,
    ApplyResult,
    Plan,
    StateEntry,
)
from rn_forge.commons.lang.types import JsonValue

from rn_forge.kiln.archetypes import KILN_REF
from rn_forge.kiln.composition import catalog
from rn_forge.kiln.composition.manager import ConfigManager
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import (
    BACKUPS,
    BACKUPS_KEPT,
    CONFIG_PATH,
    NO_APPEND,
    RENDERED,
    STATE_PATH,
)
from rn_forge.kiln.modules.base import ModuleRegistry, StarterModule
from rn_forge.kiln.modules.core import settle, umbrella
from rn_forge.kiln.modules.core.process import run
from rn_forge.kiln.utils.advice import force_command

__all__ = [
    "SCAFFOLDED_KEY",
    "CycleRefused",
    "Footprint",
    "Prepared",
    "apply",
    "classify",
    "execute",
    "plan",
    "prepare",
    "prune_backups",
    "record_scaffolded",
]

SCAFFOLDED_KEY = "scaffolded"
LEDGER_KEY = "migrations"
PIN_KEY = "kiln_ref"

UNFENCED_CODE = "core.block-unfenced"

_BACKUP_STAMP = re.compile(r"\d{8}T\d{6}Z")


@dataclass(frozen=True)
class Prepared:
    """A classified apply and the config and state store it uses."""

    store: StateStore[StateEntry]
    plan: Plan
    config: KilnConfig
    candidate: bool

    def write_paths(self) -> set[Path]:
        """Return the repository-relative footprint of this apply."""
        paths = {Path(change.path) for change in self.plan.writes}
        paths.add(STATE_PATH)
        if self.candidate:
            paths.add(CONFIG_PATH)
        return paths


class Footprint:
    """The files about to be written, as they were, so a failure can put them back.

    Add a path before writing it. Files are held under where they were before any
    recorded folder move.
    """

    def __init__(self, root: Path) -> None:
        self._root = root
        self._files: dict[Path, tuple[bytes, int]] = {}
        self._links: dict[Path, Path] = {}
        self._absent: set[Path] = set()
        self._missing: set[Path] = set()
        self._moves: list[tuple[Path, Path]] = []

    @property
    def paths(self) -> frozenset[Path]:
        """Every held path, repository-relative."""
        return frozenset(
            path.relative_to(self._root)
            for path in (*self._files, *self._links, *self._absent)
        )

    def add(self, paths: Iterable[Path]) -> None:
        """Hold each file path as it is now; the first hold of a path wins."""
        for path in paths:
            current = self._root / path
            self._note_missing(current)
            key = self._original(current)
            if key in self._files or key in self._links or key in self._absent:
                continue
            if current.is_symlink():
                self._links[key] = current.readlink()
                self._add_target(current)
            elif current.is_file():
                self._files[key] = (current.read_bytes(), current.stat().st_mode)
            else:
                self._absent.add(key)

    def add_moves(self, moves: Iterable[tuple[str, str]]) -> None:
        """Record folder renames about to happen, so :meth:`restore` undoes them."""
        for old, new in moves:
            self._note_missing(self._root / new)
            self._moves.append((self._root / old, self._root / new))

    def restore(self) -> None:
        """Undo the moves, put back every held path and remove what did not exist.

        Running it twice does nothing the second time.
        """
        for old, new in reversed(self._moves):
            if new.exists() and not old.exists():
                new.rename(old)
        for path in self._absent:
            if path.is_symlink() or path.is_file():
                path.unlink()
        for path, target in self._links.items():
            if path.is_symlink() and path.readlink() == target:
                continue
            if path.is_symlink() or path.is_file():
                path.unlink()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(target)
        for path, (content, mode) in self._files.items():
            if path.is_symlink():
                path.unlink()
            if not path.is_file() or path.read_bytes() != content:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            if path.stat().st_mode != mode:
                path.chmod(mode)
        for path in sorted(self._missing, reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()

    def _add_target(self, link: Path) -> None:
        target = link.resolve()
        base = self._root.resolve()
        if target.is_file() and target.is_relative_to(base):
            self.add([target.relative_to(base)])

    def _original(self, path: Path) -> Path:
        for old, new in reversed(self._moves):
            if path == new or new in path.parents:
                return old / path.relative_to(new)
        return path

    def _note_missing(self, path: Path) -> None:
        for parent in path.parents:
            if parent == self._root or parent.exists():
                break
            self._missing.add(self._original(parent))


class CycleRefused(AppException):
    """kiln refused to plan: :attr:`findings` says why."""

    findings: tuple[Finding, ...]

    def __init__(self, findings: Iterable[Finding]) -> None:
        self.findings = tuple(findings)
        super().__init__(
            "Refusing to apply: {}",
            "; ".join(str(finding) for finding in self.findings),
        )


def plan(
    root: Path,
    *,
    force: Iterable[str] = (),
    registry: ModuleRegistry | None = None,
) -> Plan:
    """Render every enabled module's artifacts and classify them, writing nothing.

    Args:
        root: The repo root.
        force: Paths or artifact keys whose blocking classification is approved.
        registry: The modules to draw from; this kiln's own by default.

    Raises:
        AppException: The config is invalid.
    """
    return prepare(root, force=force, registry=registry).plan


def apply(
    root: Path,
    *,
    force: Iterable[str] = (),
    dry_run: bool = False,
    registry: ModuleRegistry | None = None,
    verify: Callable[[], None] | None = None,
    starters: str | None = None,
    taken: Iterable[str] = (),
) -> ApplyResult:
    """Plan, then apply transactionally; see :func:`plan` for the arguments.

    Args:
        dry_run: Classify and report, write nothing.
        verify: Called after every write and before `state.json` is written;
            raising from it rolls the whole apply back.
        starters: The path prefix under which an absent starter file may be
            created: `""` for the whole repository, `None` for nowhere.
        taken: Migration IDs to record as taken, beside those already recorded.

    Raises:
        AppException: The config is invalid, the plan has an unapproved
            conflict, drift or missing artifact, or a write failed (after the
            tree and `state.json` were restored).
    """
    return execute(
        root,
        prepare(
            root,
            force=force,
            registry=registry,
            starters=starters,
            taken=taken,
        ),
        dry_run=dry_run,
        finalize=verify,
    )


def execute(
    root: Path,
    prepared: Prepared,
    *,
    dry_run: bool = False,
    finalize: Callable[[], None] | None = None,
    post: Callable[[], None] | None = None,
    prune: bool = True,
    footprint: Footprint | None = None,
) -> ApplyResult:
    """Execute a prepared plan, with callbacks before and after the state write.

    After a success it prunes the backups, unless `prune` is false because the
    caller can still roll the apply back. A caller passes its own `footprint` to
    add what it writes; a failure here restores it.

    Raises:
        AppException: A blocking change is unapproved, and nothing was written;
            or a write or a callback failed.
    """
    held: Footprint | None = None
    if not dry_run:
        held = footprint if footprint is not None else Footprint(root)
        held.add(prepared.write_paths())
    try:
        _refuse_unapproved(prepared.plan)
        if prepared.candidate and not dry_run:
            catalog.write(root, prepared.config)
        result = generation.apply(
            root,
            prepared.plan,
            prepared.store,
            staging_dir=root / RENDERED,
            backup_dir=root / BACKUPS,
            verify=finalize,
            dry_run=dry_run,
        )
        if post is not None and not dry_run:
            post()
    except BaseException:
        if held is not None:
            held.restore()
        raise
    if prune and not dry_run:
        prune_backups(root)
    return result


def _refuse_unapproved(planned: Plan) -> None:
    """Refuse a plan with an unapproved blocking change, naming the way out.

    Takes the place of the engine's own refusal. The command also names the
    changes already approved, or running it would be refused for those.
    """
    blocking = planned.blocking
    if not blocking:
        return
    command = force_command(
        *(c.path for c in planned.changes if c.action in BLOCKING_ACTIONS)
    )
    raise AppException(
        "Refusing to apply: {} unapproved change(s): {}. Look at each edit with "
        "`task kiln:diff`. To discard them all, run `{}`",
        len(blocking),
        ", ".join(f"{c.path} ({c.action})" for c in blocking),
        command,
    )


def prune_backups(root: Path) -> None:
    """Delete all but the `BACKUPS_KEPT` newest backup folders of *root*.

    A backup folder is named for the engine's UTC time stamp, so the names sort
    oldest first. Anything else under the backups folder is left alone.
    """
    folder = root / BACKUPS
    if not folder.is_dir():
        return
    stamped = sorted(
        path
        for path in folder.iterdir()
        if _BACKUP_STAMP.fullmatch(path.name)
        and path.is_dir()
        and not path.is_symlink()
    )
    for path in stamped[:-BACKUPS_KEPT]:
        PathUtils.delete(path)


def prepare(
    root: Path,
    *,
    config: KilnConfig | None = None,
    force: Iterable[str] = (),
    registry: ModuleRegistry | None = None,
    starters: str | None = None,
    taken: Iterable[str] = (),
) -> Prepared:
    """Classify the artifacts of the committed config or a validated candidate.

    Args:
        taken: Migration IDs to record as taken, beside those already recorded.
    """
    manager = ConfigManager(registry)
    candidate = config is not None
    if config is None:
        config = manager.load(root)
        document = DocumentUtils.read(root / CONFIG_PATH)
    else:
        document = DocumentUtils.loads(
            catalog.render(config, header=catalog.CONFIG_HEADER), ConfigFormat.TOML
        )
    artifacts = _artifacts(manager, config, root, starters=starters)
    unfenced = _unfenced(root, artifacts)
    if unfenced:
        raise CycleRefused(unfenced)

    state_path = root / STATE_PATH
    metadata: dict[str, JsonValue] = {
        PIN_KEY: config.kiln_pin.ref if config.kiln_pin else KILN_REF,
        "config_hash": ContentHash.of(
            JsonUtils.serialize(
                document,
                sort_keys=True,
                separators=(",", ":"),
            )
        ),
    }
    ledger = set(taken)
    if state_path.is_file():
        previous = StateStore(
            state_path,
            entry_type=StateEntry,
            schema_version=umbrella.STATE_SCHEMA_VERSION,
        )
        scaffolded = previous.metadata.get(SCAFFOLDED_KEY)
        if scaffolded is not None:
            metadata[SCAFFOLDED_KEY] = scaffolded
        recorded = previous.metadata.get(LEDGER_KEY)
        if isinstance(recorded, list):
            ledger.update(cast(list[str], recorded))
    metadata[LEDGER_KEY] = [*sorted(ledger)]

    store = StateStore(
        state_path,
        entry_type=StateEntry,
        schema_version=umbrella.STATE_SCHEMA_VERSION,
        metadata=metadata,
    )
    entries = store.load()
    planned = classify(root, artifacts, entries, force=force)
    return Prepared(store, planned, config, candidate)


def classify(
    root: Path,
    artifacts: Iterable[generation.Artifact],
    entries: Mapping[str, StateEntry],
    *,
    force: Iterable[str] = (),
) -> Plan:
    """Classify *artifacts* against *entries* as the engine does, then settle derived files.

    The one place kiln calls the engine's planner. A file with a derived region
    (see :mod:`~rn_forge.kiln.modules.core.derived`) is compared with that
    region emptied.
    """
    return settle.settle(
        root, generation.plan(root, artifacts, entries, force=force), entries
    )


def _artifacts(
    manager: ConfigManager,
    config: KilnConfig,
    root: Path,
    *,
    starters: str | None = None,
) -> list[generation.Artifact]:
    kept: list[generation.Artifact] = []
    for module in manager.modules_for(config):
        held: set[str] = set()
        if isinstance(module, StarterModule):
            held.update(module.starters(config, root))
        kept += [
            artifact
            for artifact in module.artifacts(config, root)
            if artifact.path not in held
            or (root / artifact.path).exists()
            or (starters is not None and artifact.path.startswith(starters))
        ]
    return kept


def _unfenced(root: Path, artifacts: Sequence[generation.Artifact]) -> list[Finding]:
    """A `core.block-unfenced` error for each `NO_APPEND` file with content but no markers.

    A blank file holds nothing the block could duplicate, so it is appended to.
    """
    message = (
        "kiln's part of this file is not fenced — put `# BEGIN rn-forge kiln` "
        "above its first line and `# END rn-forge kiln` after kiln's last "
        "contract, move any contract of your own below the END marker, then "
        "run `kiln apply --force .importlinter`"
    )
    findings: list[Finding] = []
    for artifact in artifacts:
        path = root / artifact.path
        if (
            artifact.block is None
            or artifact.path not in NO_APPEND
            or not path.is_file()
        ):
            continue
        text = _text(path)
        if text.strip() and artifact.block.extract(text) is None:
            findings.append(
                Finding(UNFENCED_CODE, Severity.ERROR, message, path=artifact.path)
            )
    return findings


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def record_scaffolded(directory: Path) -> None:
    """Record in `state.json` the files `kiln new` wrote that no artifact owns.

    Args:
        directory: The new repository, already `git init`-ed.
    """
    listed = run(
        "git-ls-files",
        "git",
        "-C",
        directory,
        "ls-files",
        "--others",
        "--exclude-standard",
        "-z",
    ).stdout
    state_path = directory / STATE_PATH
    state = DocumentUtils.read(state_path)
    owned = {entry["path"] for entry in state["entries"].values()}
    state["metadata"][SCAFFOLDED_KEY] = sorted(
        path
        for path in (listed or "").split("\0")
        if path and path not in owned and not path.startswith(".rn-forge/")
    )
    state_path.write_text(
        DocumentUtils.dumps(state, ConfigFormat.JSON), encoding="utf-8"
    )
