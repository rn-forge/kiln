"""`kiln apply`: reconciliation.

Built over a copy of the session-rendered `python-tool` repo (`rendered` in
`tests/conftest.py`) — already scaffolded and already passing every check
(`tests/test_checks_registry.py`), so each test needs no `uv init` and runs fast. The copy skips `.venv` and the various tool
caches, which `cycle.apply`/`checks.run` never touch.
"""

from __future__ import annotations

import inspect
import json
import re
import shlex
import subprocess
from collections.abc import Callable
import shutil
from pathlib import Path
from typing import Any

import pytest

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.generation import Action
from rn_forge.commons.runtime.console import OutputMode, console

from tests.conftest import new_repo, snapshot, write_config

from rn_forge.kiln.constants import ArchetypeName, BACKUPS, CONFIG_PATH, STATE_PATH
from rn_forge.kiln import archetypes, checks
from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.composition import catalog
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.instructions.artifacts import KILN_BLOCK
from rn_forge.kiln.modules.python.artifacts import IMPORTLINTER_BLOCK
from rn_forge.kiln.composition.manager import load as load_config


@pytest.fixture
def repo(
    monkeypatch: pytest.MonkeyPatch,
    rendered_copy: Callable[..., Path],
) -> Path:
    """A copy of the rendered `python-tool` repo, applied once more."""
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    (root / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    cycle.apply(root)
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def _last_json(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    out = capsys.readouterr().out.strip().splitlines()
    return json.loads(out[-1])


def test_apply_has_no_yes_option() -> None:
    assert "yes" not in inspect.signature(apply).parameters


def test_clean_repo_dry_run_json_lists_unchanged(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every artifact is settled: `unchanged`, or `skip` for a seeded one already on disk."""
    apply(dry_run=True, json=True)
    payload = _last_json(capsys)
    assert len(payload["artifacts"]) > 0
    assert all(row["action"] in ("unchanged", "skip") for row in payload["artifacts"])


def test_dry_run_writes_nothing(repo: Path) -> None:
    """A full tree snapshot before/after — covers every file, `backups/` included."""
    before = snapshot(repo)
    apply(dry_run=True)
    assert snapshot(repo) == before


def test_config_edit_then_dry_run_lists_update_and_writes_nothing(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _flip_sonar(repo)
    before = snapshot(repo)

    apply(dry_run=True, json=True)
    payload = _last_json(capsys)
    actions = {row["action"] for row in payload["artifacts"]}
    assert "update" in actions
    assert snapshot(repo) == before


def test_apply_writes_the_update_then_next_dry_run_is_clean(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _flip_sonar(repo)

    apply()
    apply(dry_run=True, json=True)
    payload = _last_json(capsys)
    assert all(row["action"] in ("unchanged", "skip") for row in payload["artifacts"])


def test_unforced_drift_is_refused_and_writes_nothing(repo: Path) -> None:
    target = repo / "Taskfile.yml"
    target.write_text(
        target.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )
    before = snapshot(repo)

    with pytest.raises(AppException, match="Taskfile.yml"):
        apply()
    assert snapshot(repo) == before


def test_force_rewrites_only_the_named_path(repo: Path) -> None:
    task_path = repo / "Taskfile.yml"
    task_path.write_text(
        task_path.read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8"
    )
    editorconfig = repo / ".editorconfig"
    original_editorconfig = editorconfig.read_text(encoding="utf-8")

    apply(force=["Taskfile.yml"])

    assert "# edit" not in task_path.read_text(encoding="utf-8")
    assert editorconfig.read_text(encoding="utf-8") == original_editorconfig


@pytest.mark.docs
def test_the_drift_runbook_s_command_restores_the_file(repo: Path) -> None:
    runbook = Path(__file__).resolve().parents[2] / (
        "docs/runbooks/recovering-from-drift.md"
    )
    paths = re.findall(
        r"task kiln:apply -- --force\s+([^`\s]+)", runbook.read_text(encoding="utf-8")
    )
    assert paths, "`task kiln:apply -- --force <path>`"
    path = paths[0]
    target = repo / path
    original = target.read_bytes()
    target.write_bytes(original + b"\n# edit\n")
    with pytest.raises(AppException):
        apply()

    apply(force=[path])

    assert target.read_bytes() == original
    backups = (p for p in (repo / BACKUPS).rglob("*") if p.is_file())
    assert any(p.read_bytes() == original + b"\n# edit\n" for p in backups)


def test_apply_classifies_once_when_refusing_or_forcing_drift(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = repo / "Taskfile.yml"
    original = target.read_bytes()
    target.write_bytes(original + b"\n# edit\n")
    classify = cycle.classify
    approved: list[tuple[str, ...]] = []

    def record_classification(*args: Any, **kwargs: Any) -> Any:
        approved.append(tuple(kwargs["force"]))
        return classify(*args, **kwargs)

    monkeypatch.setattr(cycle, "classify", record_classification)
    before = snapshot(repo)
    with pytest.raises(AppException, match="Taskfile.yml"):
        apply()
    assert snapshot(repo) == before

    apply(force=["Taskfile.yml"])

    assert target.read_bytes() == original
    assert approved == [(), ("Taskfile.yml",)]


def test_force_naming_an_unreported_path_is_refused(repo: Path) -> None:
    with pytest.raises(AppException, match=r"\.editorconfig"):
        apply(force=[".editorconfig"])


def _flip_sonar(repo: Path) -> None:
    config_path = repo / ".rn-forge" / "kiln" / "config.toml"
    text = config_path.read_text(encoding="utf-8")
    assert "# sonar = true" in text
    config_path.write_text(
        text.replace("# sonar = true", "sonar = false"), encoding="utf-8"
    )


def test_apply_does_not_recreate_a_deleted_starter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    new_repo(Path("tool"), archetype=ArchetypeName.PYTHON_TOOL, yes=True)
    root = tmp_path / "tool"
    monkeypatch.chdir(root)
    product = next(root.glob("src/*/product.py"))
    relative = product.relative_to(root).as_posix()
    product.unlink()
    capsys.readouterr()

    apply(dry_run=True, json=True)
    rows = _last_json(capsys)["artifacts"]
    assert {row["action"] for row in rows if row["path"] == relative} == {"forget"}
    assert all(row["action"] != "create" for row in rows)

    apply()
    assert not product.exists()
    capsys.readouterr()
    apply(dry_run=True, json=True)
    assert all(row["path"] != relative for row in _last_json(capsys)["artifacts"])


def test_apply_keeps_the_scaffolded_list(repo: Path) -> None:
    state = repo / STATE_PATH.as_posix()
    before = json.loads(state.read_text("utf-8"))["metadata"]["scaffolded"]
    assert before
    cycle.apply(repo)
    after = json.loads(state.read_text("utf-8"))["metadata"]["scaffolded"]
    assert after == before


_OLD_KEY = "CLAUDE.md#rn-forge kiln"
_NEW_KEY = "AGENTS.md#rn-forge kiln"


def _old_layout(root: Path) -> str:
    """Rewrite the copy into the previous layout (block in `CLAUDE.md`); return the block body."""
    agents = root / "AGENTS.md"
    text = agents.read_text(encoding="utf-8")
    body = KILN_BLOCK.extract(text)
    assert body is not None
    agents.write_text(KILN_BLOCK.remove(text), encoding="utf-8")
    claude = root / "CLAUDE.md"
    claude.write_text(
        KILN_BLOCK.render(claude.read_text(encoding="utf-8"), body), encoding="utf-8"
    )
    state_path = root / ".rn-forge" / "kiln" / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    entry = state["entries"].pop(_NEW_KEY)
    entry["path"] = "CLAUDE.md"
    state["entries"][_OLD_KEY] = entry
    state_path.write_text(
        json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return body


def test_apply_moves_the_block(repo: Path) -> None:
    claude_before = (repo / "CLAUDE.md").read_text(encoding="utf-8")
    body = _old_layout(repo)
    kiln_actions = {
        c.key: c.action
        for c in cycle.plan(repo).changes
        if c.key in (_OLD_KEY, _NEW_KEY)
    }
    assert kiln_actions == {_OLD_KEY: Action.REMOVE, _NEW_KEY: Action.INSERT}
    cycle.apply(repo)
    assert KILN_BLOCK.extract((repo / "AGENTS.md").read_text(encoding="utf-8")) == body
    claude = (repo / "CLAUDE.md").read_text(encoding="utf-8")
    assert KILN_BLOCK.extract(claude) is None
    assert claude == claude_before
    state = json.loads((repo / STATE_PATH.as_posix()).read_text(encoding="utf-8"))
    assert _NEW_KEY in state["entries"]
    assert _OLD_KEY not in state["entries"]


def test_a_second_apply_changes_nothing(repo: Path) -> None:
    _old_layout(repo)
    cycle.apply(repo)
    assert all(
        c.action in (Action.UNCHANGED, Action.SKIP) for c in cycle.plan(repo).changes
    )


def test_an_edited_old_block_blocks_until_forced(repo: Path) -> None:
    body = _old_layout(repo)
    claude = repo / "CLAUDE.md"
    text = claude.read_text(encoding="utf-8")
    at = text.index(body) + 3
    claude.write_text(text[:at] + "#" + text[at + 1 :], encoding="utf-8")
    with pytest.raises(AppException):
        cycle.apply(repo)
    cycle.apply(repo, force=["CLAUDE.md"])
    assert KILN_BLOCK.extract(claude.read_text(encoding="utf-8")) is None
    assert KILN_BLOCK.extract((repo / "AGENTS.md").read_text(encoding="utf-8")) == body


def test_a_missing_agents_md_is_created_with_the_block(repo: Path) -> None:
    body = _old_layout(repo)
    (repo / "AGENTS.md").unlink()
    cycle.apply(repo)
    assert KILN_BLOCK.extract((repo / "AGENTS.md").read_text(encoding="utf-8")) == body


def _pin(repo: Path, ref: str) -> None:
    path = repo / CONFIG_PATH
    text = path.read_text(encoding="utf-8")
    pinned = f'ref = "{ref}"'
    if "\n[kiln]\n" in text:
        text = re.sub(r"(?m)^ref = .*$", pinned, text, count=1)
    else:
        text += f"\n[kiln]\n{pinned}\n"
    path.write_text(text, encoding="utf-8")


@pytest.mark.parametrize("dry_run", [False, True])
def test_apply_refuses_when_the_config_pins_another_kiln(
    repo: Path,
    fake_install: Callable[..., Path],
    kiln_remote_sha: str,
    dry_run: bool,
) -> None:
    fake_install()
    _pin(repo, kiln_remote_sha)
    before = snapshot(repo)

    with pytest.raises(AppException) as raised:
        apply(dry_run=dry_run)

    assert "kiln.pin-mismatch" in str(raised.value)
    assert f"task kiln:pin -- {kiln_remote_sha}" in str(raised.value)
    assert snapshot(repo) == before


def test_apply_runs_when_the_config_pins_the_running_kiln(
    repo: Path, fake_install: Callable[..., Path], kiln_remote_sha: str
) -> None:
    fake_install(kiln_remote_sha)
    _pin(repo, kiln_remote_sha)

    apply()


STALE_ONE_OF = 'One of: "tag-exists", "pypi", "nx-dispatch", "none".'


def _stale_release_comment(root: Path) -> str:
    """Put an old `One of:` line on `[ci] release`; return the config text."""
    path = root / CONFIG_PATH
    text = path.read_text(encoding="utf-8")
    edited = re.sub(
        r"^# One of: .*\n(?=# Default: .*\n#? ?release = )",
        f"# {STALE_ONE_OF}\n",
        text,
        flags=re.M,
    )
    assert edited != text
    path.write_text(edited, encoding="utf-8")
    return edited


def test_apply_rewrites_stale_config_comments(repo: Path) -> None:
    before = load_config(repo).document.model_dump()
    _stale_release_comment(repo)

    apply()

    config = load_config(repo)
    assert (repo / CONFIG_PATH).read_text(encoding="utf-8") == catalog.render(
        config, header=catalog.CONFIG_HEADER
    )
    assert STALE_ONE_OF not in (repo / CONFIG_PATH).read_text(encoding="utf-8")
    assert config.document.model_dump() == before


def test_apply_keeps_an_unset_release_commented_out(repo: Path) -> None:
    apply()

    text = (repo / CONFIG_PATH).read_text(encoding="utf-8")
    assert re.search(r"^# release = ", text, flags=re.M)
    assert not re.search(r"^release = ", text, flags=re.M)


def test_apply_replaces_a_user_comment(repo: Path) -> None:
    path = repo / CONFIG_PATH
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace("[repository]\n", "[repository]\n# my note\n", 1),
        encoding="utf-8",
    )
    assert "# my note" in path.read_text(encoding="utf-8")

    apply()

    assert "# my note" not in path.read_text(encoding="utf-8")


def test_apply_dry_run_leaves_config_untouched(repo: Path) -> None:
    _stale_release_comment(repo)
    before = (repo / CONFIG_PATH).read_bytes()

    apply(dry_run=True)

    assert (repo / CONFIG_PATH).read_bytes() == before


_FLAT_EPIC = "# E2 — X\n\n|  |  |\n| -- | -- |\n| **State** | New |\n"


def _flat_epic(repo: Path) -> None:
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    page = repo / "docs/specs/epics/E2-x/index.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(_FLAT_EPIC, encoding="utf-8")


def test_apply_moves_a_flat_epic_into_its_range(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _flat_epic(repo)

    apply()

    assert (repo / "docs/specs/epics/E1-E10/E2-x/index.md").is_file()
    assert not (repo / "docs/specs/epics/E2-x").exists()
    assert (
        "moved docs/specs/epics/E2-x -> docs/specs/epics/E1-E10/E2-x"
        in capsys.readouterr().out
    )
    assert "docs.naming" not in [f.code for f in checks.run(repo)]


def test_apply_moves_a_flat_release_into_its_range(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    page = repo / "docs/releases/release-3/index.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        "# Release 3\n\n|  |  |\n| -- | -- |\n| **Status** | planned |\n\n"
        "## Scope\n\n<!-- BEGIN derived scope -->\n<!-- END derived scope -->\n",
        encoding="utf-8",
    )

    apply()

    assert (repo / "docs/releases/R1-R10/release-3/index.md").is_file()
    assert not (repo / "docs/releases/release-3").exists()
    assert (
        "moved docs/releases/release-3 -> docs/releases/R1-R10/release-3"
        in capsys.readouterr().out
    )
    assert "docs.naming" not in [f.code for f in checks.run(repo)]


def test_apply_dry_run_reports_the_move_and_moves_nothing(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _flat_epic(repo)

    apply(dry_run=True, json=True)

    payload = _last_json(capsys)
    assert payload["moves"] == [
        {
            "old": "docs/specs/epics/E2-x",
            "new": "docs/specs/epics/E1-E10/E2-x",
        }
    ]
    assert (repo / "docs/specs/epics/E2-x/index.md").is_file()
    assert not (repo / "docs/specs/epics/E1-E10").exists()


def _flat_release(repo: Path) -> None:
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    page = repo / "docs/releases/release-3/index.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        "# Release 3\n\n|  |  |\n| -- | -- |\n| **Status** | planned |\n\n"
        "## Scope\n\n<!-- BEGIN derived scope -->\n<!-- END derived scope -->\n",
        encoding="utf-8",
    )


def _flat_epic_and_release(repo: Path) -> None:
    _flat_epic(repo)
    _flat_release(repo)
    page = repo / "docs/specs/epics/E2-x/index.md"
    page.write_text(
        _FLAT_EPIC + "\n[r](../../../releases/release-3/index.md)\n",
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "pending",
    [_flat_epic, _flat_release, _flat_epic_and_release],
    ids=["epic", "release", "both"],
)
def test_a_dry_run_reports_what_apply_then_does(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    pending: Callable[[Path], None],
) -> None:
    pending(repo)
    before = snapshot(repo)

    apply(dry_run=True, json=True)
    reported = _last_json(capsys)

    assert snapshot(repo) == before
    assert not list(repo.glob("docs/specs/epics/E1-E10"))
    assert not list(repo.glob("docs/releases/R1-R10"))
    assert reported["moves"]

    apply(json=True)
    assert reported == _last_json(capsys)


def test_a_dry_run_writes_nothing_through_a_symlink(repo: Path) -> None:
    _flat_epic(repo)
    page = repo / "docs/adr/ADR-0001.md"
    page.write_text("# a\n\n[e](../specs/epics/E2-x/index.md)\n", encoding="utf-8")
    (repo / "notes.md").symlink_to(page)
    before = snapshot(repo)

    apply(dry_run=True)

    assert snapshot(repo) == before


@pytest.mark.parametrize("target", ["..", "../.."])
def test_a_dry_run_with_a_link_to_a_parent_reports_what_apply_does(
    repo: Path, capsys: pytest.CaptureFixture[str], target: str
) -> None:
    _flat_epic(repo)
    (repo / "scripts").mkdir(exist_ok=True)
    (repo / "scripts/up").symlink_to(target)
    before = snapshot(repo / "docs")

    apply(dry_run=True, json=True)
    reported = _last_json(capsys)

    assert snapshot(repo / "docs") == before
    assert reported["moves"]

    apply(json=True)
    assert reported == _last_json(capsys)


@pytest.mark.parametrize("absolute", [False, True], ids=["relative", "absolute"])
def test_a_dry_run_reports_the_relinks_apply_makes_with_a_linked_page(
    repo: Path, capsys: pytest.CaptureFixture[str], absolute: bool
) -> None:
    _flat_epic(repo)
    page = repo / "docs/adr/ADR-0001.md"
    page.write_text("# a\n\n[e](../specs/epics/E2-x/index.md)\n", encoding="utf-8")
    (repo / "notes.md").symlink_to(page if absolute else page.relative_to(repo))

    apply(dry_run=True, json=True)
    reported = _last_json(capsys)

    apply(json=True)
    assert reported["relinked"] == _last_json(capsys)["relinked"]


@pytest.mark.parametrize("absolute", [False, True], ids=["relative", "absolute"])
def test_a_dry_run_leaves_a_linked_file_outside_the_repository(
    repo: Path, absolute: bool
) -> None:
    _flat_epic(repo)
    outside = repo.parent / "outside.md"
    outside.write_text("[e](docs/specs/epics/E2-x/index.md)\n", encoding="utf-8")
    (repo / "notes.md").symlink_to(outside if absolute else "../outside.md")
    before = outside.read_bytes()

    apply(dry_run=True)

    assert outside.read_bytes() == before


def test_a_dry_run_ignores_a_dangling_link(repo: Path) -> None:
    _flat_epic(repo)
    (repo / "notes.md").symlink_to("missing.md")

    apply(dry_run=True)


_IDS = [
    "block_entries",
    "derived_fences",
    "epic_ranges",
    "flat_archetype",
    "legacy_tree",
    "lifecycle_flag",
    "no_package_tooling",
    "release_ranges",
    "sparse_config",
    "unused_keys",
]


def _metadata(repo: Path) -> dict[str, Any]:
    return json.loads((repo / STATE_PATH).read_text(encoding="utf-8"))["metadata"]


def _without_ledger(repo: Path) -> None:
    """Make the state look as an older kiln left it."""
    path = repo / STATE_PATH
    state = json.loads(path.read_text(encoding="utf-8"))
    state["metadata"].pop("migrations", None)
    state["metadata"].pop("kiln_ref", None)
    state["metadata"]["kiln_version"] = "0.1.0"
    path.write_text(json.dumps(state), encoding="utf-8")


def test_apply_records_the_migrations_and_the_pin(repo: Path) -> None:
    _without_ledger(repo)
    pin = load_config(repo).kiln_pin
    assert pin is not None

    for _ in range(2):
        apply()
        metadata = _metadata(repo)
        assert metadata["migrations"] == _IDS
        assert metadata["kiln_ref"] == pin.ref
        assert "kiln_version" not in metadata


def test_apply_without_a_pin_records_the_default_ref(repo: Path) -> None:
    document = DocumentUtils.read_document(repo / CONFIG_PATH)
    del document["kiln"]
    DocumentUtils.write_document(repo / CONFIG_PATH, document)

    apply()

    assert _metadata(repo)["kiln_ref"] == archetypes.KILN_REF


def test_apply_keeps_an_id_it_does_not_know(repo: Path) -> None:
    path = repo / STATE_PATH
    state = json.loads(path.read_text(encoding="utf-8"))
    state["metadata"].setdefault("migrations", []).append("gone_migration")
    path.write_text(json.dumps(state), encoding="utf-8")

    apply()

    recorded = _metadata(repo)["migrations"]
    assert "gone_migration" in recorded
    assert recorded == sorted(recorded)


def test_a_dry_run_leaves_the_ledger(repo: Path) -> None:
    _without_ledger(repo)
    before = (repo / STATE_PATH).read_bytes()

    apply(dry_run=True)

    assert (repo / STATE_PATH).read_bytes() == before


def test_a_failed_apply_leaves_the_ledger(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without_ledger(repo)
    before = (repo / STATE_PATH).read_bytes()

    def boom(*args: object, **kwargs: object) -> None:
        raise AppException("boom")

    monkeypatch.setattr("rn_forge.kiln.commands.reconcile.output.fail_on_errors", boom)
    with pytest.raises(AppException):
        apply()

    assert (repo / STATE_PATH).read_bytes() == before


def test_apply_leaves_an_existing_json_proxy_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        backend="fastapi",
        frontend="angular",
    )
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"@rn-forge/ng": "^0.9.0"}}), encoding="utf-8"
    )
    web = tmp_path / "apps" / "web"
    (web / "src" / "app").mkdir(parents=True)
    (web / "src" / "app" / "app.config.ts").write_text("// stock\n", encoding="utf-8")
    proxy = web / "proxy.conf.json"
    proxy.write_bytes(b'{"/v1": {"target": "http://localhost:9999"}}\n')
    before = proxy.read_bytes()
    monkeypatch.chdir(tmp_path)

    apply()

    assert proxy.read_bytes() == before
    console.set_mode(OutputMode.PLAIN)


def _change_doctor_full(repo: Path) -> None:
    config = repo / CONFIG_PATH
    text = config.read_text(encoding="utf-8")
    edited = text.replace(
        '# doctor_full = "every-run"', 'doctor_full = "default-branch"'
    )
    assert edited != text
    config.write_text(edited, encoding="utf-8")


_OWN_JOB = "jobs:\n  a:\n    permissions: {}\n    steps:\n      - "


@pytest.mark.parametrize(
    ("path", "text", "code"),
    [
        (
            ".github/workflows/own.yml",
            _OWN_JOB + "uses: actions/checkout@v4\n",
            "ci.unpinned",
        ),
        (".github/workflows/own.yml", _OWN_JOB + "run: pytest\n", "ci.entrypoint"),
        (
            "docs/specs/epics/E1-E10/E2-x/index.md",
            "# E2 — X\n\n| | |\n| -- | -- |\n| **State** | Bogus |\n\nText.\n",
            "docs.work-invalid-state",
        ),
    ],
)
def test_a_mistake_in_repository_content_does_not_stop_an_apply(
    repo: Path, path: str, text: str, code: str
) -> None:
    page = repo / path
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(text, encoding="utf-8")
    _change_doctor_full(repo)
    workflow = repo / ".github" / "workflows" / "ci.yml"
    before = workflow.read_text(encoding="utf-8")

    apply()

    assert workflow.read_text(encoding="utf-8") != before
    assert code in {f.code for f in checks.run(repo) if f.is_error}


@pytest.mark.parametrize(
    ("default", "broken"),
    [
        (
            "# includes = []",
            'includes = [{ namespace = "own", taskfile = "tasks/own.yml" }]\n'
            'extra_refs = { test = ["own:ghost"] }',
        ),
        ("# setup = []", 'setup = ["./.github/actions/ghost"]'),
    ],
)
def test_a_config_naming_something_missing_stops_an_apply(
    repo: Path, default: str, broken: str
) -> None:
    config = repo / CONFIG_PATH
    text = config.read_text(encoding="utf-8")
    assert default in text
    config.write_text(text.replace(default, broken, 1), encoding="utf-8")
    _change_doctor_full(repo)
    workflow = repo / ".github" / "workflows" / "ci.yml"
    before = workflow.read_text(encoding="utf-8")

    with pytest.raises(AppException, match=r"check\(s\) failed"):
        apply()

    assert workflow.read_text(encoding="utf-8") == before


def test_a_circle_in_extra_refs_stops_an_apply(repo: Path) -> None:
    config = repo / CONFIG_PATH
    text = config.read_text(encoding="utf-8")
    default = "# includes = []"
    assert default in text
    config.write_text(
        text.replace(default, 'extra_refs = { lint = ["validate"] }', 1),
        encoding="utf-8",
    )
    _change_doctor_full(repo)
    workflow = repo / ".github" / "workflows" / "ci.yml"
    before = workflow.read_text(encoding="utf-8")

    with pytest.raises(AppException, match=r"check\(s\) failed"):
        apply()

    assert workflow.read_text(encoding="utf-8") == before


@pytest.mark.parametrize(
    ("default", "broken", "code"),
    [
        (
            "# includes = []",
            'includes = [{ namespace = "own", taskfile = "tasks/own.yml" }]\n'
            'extra_refs = { test = ["own:ghost"] }',
            "taskgraph.unresolved",
        ),
        ("# setup = []", 'setup = ["./.github/actions/ghost"]', "ci.hook-missing"),
    ],
)
def test_a_failed_apply_prints_the_code_of_the_finding(
    repo: Path,
    default: str,
    broken: str,
    code: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = repo / CONFIG_PATH
    text = config.read_text(encoding="utf-8")
    assert default in text
    config.write_text(text.replace(default, broken, 1), encoding="utf-8")
    _change_doctor_full(repo)
    capsys.readouterr()

    with pytest.raises(AppException, match=r"check\(s\) failed"):
        apply()

    captured = capsys.readouterr()
    assert f"[{code}]" in captured.out + captured.err


def test_an_apply_names_the_severity_of_what_stopped_it(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = repo / CONFIG_PATH
    text = config.read_text(encoding="utf-8")
    assert "# setup = []" in text
    config.write_text(
        text.replace("# setup = []", 'setup = ["./.github/actions/ghost"]', 1),
        encoding="utf-8",
    )
    _change_doctor_full(repo)
    capsys.readouterr()

    with pytest.raises(AppException, match=r"check\(s\) failed"):
        apply()

    printed = capsys.readouterr().err.splitlines()
    assert any(line.startswith("error: ") for line in printed)


def _append(root: Path, relative: str, text: str = "\n# edit\n") -> None:
    path = root / relative
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def _edit_block(root: Path) -> None:
    path = root / "AGENTS.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(KILN_BLOCK.render(text, "edited\n"), encoding="utf-8")


def _remove_block(root: Path) -> None:
    path = root / "AGENTS.md"
    path.write_text(
        KILN_BLOCK.remove(path.read_text(encoding="utf-8")), encoding="utf-8"
    )


def _forced(message: str) -> list[str]:
    """The `--force` values of the command *message* quotes last."""
    command = re.findall(r"`(task kiln:apply -- [^`]+)`", message)[-1]
    words = shlex.split(command)
    assert words[:3] == ["task", "kiln:apply", "--"]
    assert set(words[3::2]) == {"--force"}
    return words[4::2]


def _findings(root: Path, relative: str) -> list[str]:
    return [f.message for f in checks.run(root) if f.path == relative]


@pytest.mark.parametrize(
    ("relative", "damage"),
    [
        ("Taskfile.yml", lambda root: _append(root, "Taskfile.yml")),
        ("AGENTS.md", _edit_block),
        ("Taskfile.yml", lambda root: (root / "Taskfile.yml").unlink()),
        ("AGENTS.md", _remove_block),
        ("AGENTS.md", lambda root: (root / "AGENTS.md").unlink()),
    ],
    ids=[
        "edited-file",
        "edited-block",
        "missing-file",
        "missing-block",
        "missing-file-holding-a-block",
    ],
)
def test_the_command_doctor_prints_restores_the_file(
    repo: Path, relative: str, damage: Callable[[Path], None]
) -> None:
    damage(repo)
    (message,) = [m for m in _findings(repo, relative) if "managed" in m]

    apply(force=_forced(message))

    assert _findings(repo, relative) == []


def test_a_refused_apply_names_a_command_that_works(repo: Path) -> None:
    _append(repo, "Taskfile.yml")
    _append(repo, ".editorconfig")
    (repo / "tasks" / "quality.yml").unlink()
    before = snapshot(repo)

    with pytest.raises(AppException) as raised:
        apply()

    message = raised.value.message
    assert message.startswith("Refusing to apply: 3 unapproved change(s): ")
    assert "Taskfile.yml (drift)" in message
    assert "`task kiln:diff`" in message
    forced = _forced(message)
    assert sorted(forced) == [".editorconfig", "Taskfile.yml", "tasks/quality.yml"]
    assert snapshot(repo) == before

    apply(force=forced)


def test_a_refusal_after_a_partial_approval_names_every_file(repo: Path) -> None:
    _append(repo, "Taskfile.yml")
    _append(repo, ".editorconfig")

    with pytest.raises(AppException) as raised:
        apply(force=["Taskfile.yml"])

    message = raised.value.message
    assert message.startswith("Refusing to apply: 1 unapproved change(s): ")
    forced = _forced(message)
    assert sorted(forced) == [".editorconfig", "Taskfile.yml"]

    apply(force=forced)


def test_a_missing_importlinter_block_says_to_restore_the_markers(
    repo: Path,
) -> None:
    path = repo / ".importlinter"
    text = IMPORTLINTER_BLOCK.remove(path.read_text(encoding="utf-8"))
    own = "\n[importlinter:contract:own]\nname = own\ntype = independence\n"
    path.write_text(text + own, encoding="utf-8")

    (message,) = _findings(repo, ".importlinter")

    begin, end = "# BEGIN rn-forge kiln", "# END rn-forge kiln"
    assert f"`{begin}`" in message
    assert f"`{end}`" in message

    path.write_text(f"{begin}\n{end}\n{text}{own}", encoding="utf-8")
    apply(force=_forced(message))

    assert _findings(repo, ".importlinter") == []


def _python_version(repo: Path, text: str) -> Path:
    path = repo / ".python-version"
    path.write_text(text, encoding="utf-8")
    return path


def _said(capsys: pytest.CaptureFixture[str]) -> str:
    captured = capsys.readouterr()
    return " ".join((captured.out + captured.err).split())


def test_apply_raises_an_old_python_version(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _python_version(repo, "3.13\n")

    apply()

    assert path.read_text(encoding="utf-8") == "3.14\n"
    assert "3.13 → 3.14" in _said(capsys)
    apply()
    assert "3.13 → 3.14" not in _said(capsys)


def test_apply_writes_a_missing_python_version(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / ".python-version").unlink(missing_ok=True)

    apply()

    assert (repo / ".python-version").read_text(encoding="utf-8") == "3.14\n"
    assert "Python version 3.14 written to .python-version" in _said(capsys)


def test_apply_keeps_a_newer_python_version(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _python_version(repo, "3.99\n")

    apply()

    assert path.read_bytes() == b"3.99\n"
    assert ".python-version" not in _said(capsys)


def test_apply_says_when_it_cannot_read_the_python_version(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _python_version(repo, "latest\n")

    apply()

    assert path.read_bytes() == b"latest\n"
    assert ".python-version names no version kiln can read" in _said(capsys)


def test_a_dry_run_leaves_an_old_python_version(repo: Path) -> None:
    path = _python_version(repo, "3.13\n")

    apply(dry_run=True)

    assert path.read_bytes() == b"3.13\n"
