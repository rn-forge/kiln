"""`core` artifacts and the cycle adapter."""

from __future__ import annotations

from tests.conftest import module_findings

import datetime as dt
import inspect
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.paths import PathUtils
from rn_forge.commons.generation import Action, ArtifactKind, StateEntry
from rn_forge.commons.fs.state import StateStore

from rn_forge.kiln.constants import BACKUPS, RENDERED, STATE_PATH
from rn_forge.kiln import checks
from rn_forge.kiln.modules.core.checks import generated, pin
from rn_forge.kiln.modules.core import CORE, umbrella
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.cycle import CycleRefused
from rn_forge.kiln.modules.docs import generate
from rn_forge.kiln.modules.python import PYTHON
from rn_forge.kiln.composition.manager import load as load_config

CONFIG = 'schema_version = 1\n\n[repository]\nname = "demo"\nowner = "rn-forge"\narchetype = "python-app"\n'
STATE = Path(STATE_PATH.as_posix())
TAPLO = Path(sys.executable).parent / "taplo"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    config = repo / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(CONFIG, encoding="utf-8")
    return repo


@pytest.fixture
def home(tmp_path: Path) -> Path:
    return tmp_path / "home"


def actions(root: Path, home: Path, **kwargs) -> dict[str, Action]:
    return {change.key: change.action for change in cycle.plan(root, **kwargs).changes}


def _apply_and_generate(root: Path) -> None:
    cycle.apply(root)
    generate.generate(root)


DOCS_KEYS = frozenset({".github/workflows/_docs.yml", "mkdocs.yml", "tasks/docs.yml"})


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and BACKUPS not in path.relative_to(root).parents
        and RENDERED not in path.relative_to(root).parents
    }


def test_applying_core_into_an_empty_directory_only_creates_and_inserts(
    root: Path, home: Path
) -> None:
    planned = {
        key: action
        for key, action in actions(root, home).items()
        if key not in DOCS_KEYS and not key.startswith("docs/")
    }
    assert planned == {
        ".editorconfig": Action.CREATE,
        ".mdformat.toml": Action.CREATE,
        ".taplo.toml": Action.CREATE,
        ".yamlfmt.yaml": Action.CREATE,
        "demo.code-workspace": Action.CREATE,
        ".gitignore#rn-forge kiln": Action.INSERT,
        ".importlinter#rn-forge kiln": Action.INSERT,
        "Taskfile.yml": Action.CREATE,
        "tasks/workspace.yml": Action.CREATE,
        "tasks/quality.yml": Action.CREATE,
        "tasks/python.yml": Action.CREATE,
        "tasks/kiln.yml": Action.CREATE,
        "tasks/deps.yml": Action.CREATE,
        "tasks/ci.yml": Action.CREATE,
        "tasks/sonar.yml": Action.CREATE,
        ".github/actions/setup/action.yml": Action.CREATE,
        ".github/workflows/ci.yml": Action.CREATE,
        ".github/workflows/_integration.yml": Action.CREATE,
        ".github/workflows/_smoke.yml": Action.CREATE,
        ".github/workflows/_sonar.yml": Action.CREATE,
        ".github/workflows/_release.yml": Action.CREATE,
        ".github/workflows/_verify-release.yml": Action.CREATE,
        ".github/dependabot.yml": Action.CREATE,
        "sonar-project.properties": Action.CREATE,
        "AGENTS.md#rn-forge kiln": Action.INSERT,
        ".rn-forge/kiln/standard.md": Action.CREATE,
    }
    cycle.apply(root)
    for path in (
        ".editorconfig",
        ".mdformat.toml",
        ".taplo.toml",
        ".yamlfmt.yaml",
        "demo.code-workspace",
        ".gitignore",
        ".importlinter",
        "Taskfile.yml",
        "tasks/workspace.yml",
        "tasks/quality.yml",
        "tasks/python.yml",
        "tasks/kiln.yml",
        "tasks/ci.yml",
        ".github/actions/setup/action.yml",
        ".github/workflows/ci.yml",
        "sonar-project.properties",
        "AGENTS.md",
        ".rn-forge/kiln/standard.md",
        STATE_PATH.as_posix(),
    ):
        assert (root / path).is_file(), path
    assert ".rn-forge/kiln/backups/" in (root / ".gitignore").read_text(
        encoding="utf-8"
    )


def test_mdformat_config_is_seeded_once(tmp_path: Path, home: Path) -> None:
    root = tmp_path / "absent"
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(CONFIG, encoding="utf-8")
    cycle.apply(root)
    seeded = root / ".mdformat.toml"
    assert seeded.is_file()
    assert "standard.md" not in seeded.read_text(encoding="utf-8")

    existing = tmp_path / "present"
    config = existing / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(CONFIG, encoding="utf-8")
    expected = "wrap = 100\n"
    existing_file = existing / ".mdformat.toml"
    existing_file.write_text(expected, encoding="utf-8")
    cycle.apply(existing)
    assert existing_file.read_text(encoding="utf-8") == expected


def test_taplo_config_is_seeded_once(tmp_path: Path, home: Path) -> None:
    root = tmp_path / "absent"
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(CONFIG, encoding="utf-8")
    cycle.apply(root)
    seeded = root / ".taplo.toml"
    assert seeded.is_file()
    assert 'include = ["**/*.toml"]' in seeded.read_text(encoding="utf-8")

    existing = tmp_path / "present"
    config = existing / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(CONFIG, encoding="utf-8")
    expected = "include = []\n"
    existing_file = existing / ".taplo.toml"
    existing_file.write_text(expected, encoding="utf-8")
    cycle.apply(existing)
    assert existing_file.read_text(encoding="utf-8") == expected


def test_seeded_toml_is_taplo_clean(root: Path, home: Path) -> None:
    cycle.apply(root)
    for relative in (".mdformat.toml", ".taplo.toml"):
        result = subprocess.run(
            [str(TAPLO), "fmt", "--check", "--diff", relative],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr


def test_the_yaml_config_is_seeded_once(tmp_path: Path, home: Path) -> None:
    root = tmp_path / "absent"
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(CONFIG, encoding="utf-8")
    cycle.apply(root)
    seeded = root / ".yamlfmt.yaml"
    assert seeded.is_file()
    assert "**/pnpm-lock.yaml" in seeded.read_text(encoding="utf-8")

    existing = tmp_path / "present"
    config = existing / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(CONFIG, encoding="utf-8")
    expected = "formatter:\n  type: basic\n"
    existing_file = existing / ".yamlfmt.yaml"
    existing_file.write_text(expected, encoding="utf-8")
    cycle.apply(existing)
    assert existing_file.read_text(encoding="utf-8") == expected


def test_the_seeded_config_is_a_clean_yaml_file(root: Path, home: Path) -> None:
    cycle.apply(root)
    result = subprocess.run(
        [str(Path(sys.executable).parent / "yamlfmt"), "-lint", ".yamlfmt.yaml"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_workspace_file_is_one_relative_folder(
    root: Path, home: Path, tmp_path: Path
) -> None:
    cycle.apply(root)
    text = (root / "demo.code-workspace").read_text(encoding="utf-8")
    assert json.loads(text) == {"folders": [{"path": "."}]}
    assert str(root) not in text
    assert str(Path.home()) not in text

    moved = tmp_path / "elsewhere" / "checkout"
    shutil.copytree(root, moved)
    workspace = moved / "demo.code-workspace"
    (folder,) = json.loads(workspace.read_text(encoding="utf-8"))["folders"]
    assert (workspace.parent / folder["path"]).resolve() == moved.resolve()


def test_apply_preserves_user_edits_to_the_workspace_file(
    root: Path, home: Path
) -> None:
    cycle.apply(root)
    workspace = root / "demo.code-workspace"
    edited = '{"folders": [{"path": "."}], "settings": {"editor.tabSize": 2}}\n'
    workspace.write_text(edited, encoding="utf-8")

    cycle.apply(root)
    assert workspace.read_text(encoding="utf-8") == edited


def test_a_freshly_applied_repo_passes_the_generated_check(
    root: Path, home: Path
) -> None:
    cycle.apply(root)
    assert generated.check(load_config(root), root) == []


def test_a_second_apply_is_unchanged_and_leaves_state_byte_identical(
    root: Path, home: Path
) -> None:
    _apply_and_generate(root)
    before = (root / STATE).read_bytes()

    assert set(actions(root, home).values()) <= {Action.UNCHANGED, Action.SKIP}
    cycle.apply(root)
    assert (root / STATE).read_bytes() == before


def test_config_hash_ignores_comments_and_layout(root: Path, home: Path) -> None:
    cycle.apply(root)
    before = (root / STATE).read_bytes()

    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        "# a comment\n\n"
        + CONFIG.replace("[repository]\n", "[repository]\n# moved\n")
        + "\n",
        encoding="utf-8",
    )
    cycle.apply(root)

    assert (root / STATE).read_bytes() == before


def test_config_hash_follows_a_value(root: Path, home: Path) -> None:
    cycle.apply(root)
    first = json.loads((root / STATE).read_text(encoding="utf-8"))["metadata"]

    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        CONFIG.replace('owner = "rn-forge"', 'owner = "other"'), encoding="utf-8"
    )
    cycle.apply(root)
    second = json.loads((root / STATE).read_text(encoding="utf-8"))["metadata"]

    assert first["config_hash"] != second["config_hash"]


def test_a_hand_edited_artifact_is_drift_and_nothing_is_written(
    root: Path, home: Path
) -> None:
    cycle.apply(root)
    editorconfig = root / ".editorconfig"
    editorconfig.write_text("root = false\n", encoding="utf-8")
    before = snapshot(root)

    assert actions(root, home)[".editorconfig"] is Action.DRIFT
    with pytest.raises(AppException, match="unapproved"):
        cycle.apply(root)
    assert snapshot(root) == before


def test_forcing_a_drifted_path_rewrites_only_it(root: Path, home: Path) -> None:
    _apply_and_generate(root)
    rendered = (root / ".editorconfig").read_bytes()
    (root / ".editorconfig").write_text("root = false\n", encoding="utf-8")
    before = snapshot(root)

    planned = cycle.plan(root, force=[".editorconfig"])
    assert [change.path for change in planned.writes] == [".editorconfig"]
    cycle.apply(root, force=[".editorconfig"])

    after = snapshot(root)
    assert after.pop(".editorconfig") == rendered
    before.pop(".editorconfig")
    assert after == before


def test_find_root_from_a_nested_directory_returns_the_repo_root(
    root: Path,
) -> None:
    nested = root / "src" / "demo" / "deep"
    nested.mkdir(parents=True)
    assert umbrella.find_root(nested) == root.resolve()


def test_a_write_failure_mid_transaction_rolls_everything_back(
    root: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (root / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    state = root / STATE
    state.write_text(
        json.dumps(
            {
                "schema_version": "1",
                "entries": {"README.md": {"path": "README.md", "kind": "seeded"}},
            }
        ),
        encoding="utf-8",
    )
    before = snapshot(root)
    original = PathUtils.atomic_write
    written: list[Path] = []

    def failing(content, path, *args, **kwargs):
        if Path(path) == root / ".gitignore":
            raise OSError("disk full")
        written.append(Path(path))
        return original(content, path, *args, **kwargs)

    monkeypatch.setattr(PathUtils, "atomic_write", staticmethod(failing))
    with pytest.raises(AppException, match="rolled back"):
        cycle.apply(root)

    assert root / ".editorconfig" in written  # the failure really was mid-transaction
    assert snapshot(root) == before


def test_core_checks_report_what_doctor_only_generated_reports(
    root: Path, home: Path
) -> None:
    cycle.apply(root)
    (root / ".editorconfig").write_text("root = false\n", encoding="utf-8")
    (root / ".gitignore").write_text("", encoding="utf-8")

    from_doctor = [str(finding) for finding in generated.check(load_config(root), root)]
    from_core = [
        str(finding)
        for finding in module_findings("core", load_config(root), root)
        if not finding.code.startswith(("kiln.pin", "config-comments"))
    ]
    assert len(from_doctor) == 2
    assert from_core == from_doctor


IMPORTLINTER_KEY = ".importlinter#rn-forge kiln"
END_MARKER = "# END rn-forge kiln"


def test_new_repo_gets_a_fenced_importlinter(root: Path, home: Path) -> None:
    cycle.apply(root)
    first = (root / ".importlinter").read_text(encoding="utf-8").splitlines()[0]
    assert first == "# BEGIN rn-forge kiln"
    assert actions(root, home)[IMPORTLINTER_KEY] is Action.UNCHANGED


def test_own_contract_below_the_block_survives(root: Path, home: Path) -> None:
    cycle.apply(root)
    path = root / ".importlinter"
    own = "\n[importlinter:contract:mine]\nname = mine\ntype = forbidden\n"
    path.write_text(path.read_text(encoding="utf-8") + own, encoding="utf-8")
    before = path.read_bytes()

    assert actions(root, home)[IMPORTLINTER_KEY] is Action.UNCHANGED
    cycle.apply(root)
    assert path.read_bytes() == before
    assert actions(root, home)[IMPORTLINTER_KEY] is Action.UNCHANGED


def test_unfenced_importlinter_is_refused(root: Path, home: Path) -> None:
    path = root / ".importlinter"
    path.write_text("[importlinter]\nroot_package = demo\n", encoding="utf-8")
    before = snapshot(root)

    with pytest.raises(CycleRefused) as refused:
        cycle.plan(root)
    (finding,) = refused.value.findings
    assert finding.code == "core.block-unfenced"
    assert finding.path == ".importlinter"
    assert snapshot(root) == before


def test_cycle_has_no_adoption_api() -> None:
    for name in ("adoption_plan", "fence", "unfenced", "_adopted"):
        assert not hasattr(cycle, name)
    for function in (cycle.plan, cycle.apply, cycle.prepare):
        assert "adopt" not in inspect.signature(function).parameters


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_footprint_puts_back_bytes_modes_and_absence(tmp_path: Path) -> None:
    script = _write(tmp_path, "run.sh", "old script")
    script.chmod(0o755)
    gone = _write(tmp_path, "gone.txt", "kept")
    new = tmp_path / "made/deep/new.txt"
    footprint = cycle.Footprint(tmp_path)
    footprint.add([Path("run.sh"), Path("gone.txt"), Path("made/deep/new.txt")])
    script.write_text("new script", encoding="utf-8")
    script.chmod(0o644)
    gone.unlink()
    _write(tmp_path, "made/deep/new.txt", "n")

    footprint.restore()

    assert script.read_text(encoding="utf-8") == "old script"
    assert script.stat().st_mode & 0o777 == 0o755
    assert gone.read_text(encoding="utf-8") == "kept"
    assert not new.exists()
    assert not (tmp_path / "made").exists()


def test_footprint_leaves_what_it_does_not_hold(tmp_path: Path) -> None:
    held = _write(tmp_path, "docs/held.md", "h1")
    other = _write(tmp_path, "docs/other.md", "o1")
    footprint = cycle.Footprint(tmp_path)
    footprint.add([Path("docs/held.md")])
    held.write_text("h2", encoding="utf-8")
    other.write_text("o2", encoding="utf-8")
    late = _write(tmp_path, "docs/late.md", "late")

    footprint.restore()

    assert held.read_text(encoding="utf-8") == "h1"
    assert other.read_text(encoding="utf-8") == "o2"
    assert late.read_text(encoding="utf-8") == "late"


def test_footprint_keeps_the_first_hold(tmp_path: Path) -> None:
    page = _write(tmp_path, "a.txt", "first")
    footprint = cycle.Footprint(tmp_path)
    footprint.add([Path("a.txt")])
    page.write_text("second", encoding="utf-8")
    footprint.add([Path("a.txt")])
    page.write_text("third", encoding="utf-8")

    footprint.restore()

    assert page.read_text(encoding="utf-8") == "first"


def test_footprint_renames_a_moved_folder_back(tmp_path: Path) -> None:
    old = tmp_path / "docs/e/x"
    moved = tmp_path / "docs/e/range/x"
    _write(tmp_path, "docs/e/x/a.md", "a1")
    _write(tmp_path, "docs/e/x/run.sh", "run").chmod(0o755)
    _write(tmp_path, "docs/e/x/untracked.tmp", "tmp")
    footprint = cycle.Footprint(tmp_path)
    footprint.add([Path("docs/e/x/a.md")])
    footprint.add_moves([("docs/e/x", "docs/e/range/x")])
    moved.parent.mkdir(parents=True)
    old.rename(moved)
    footprint.add([Path("docs/e/range/x/a.md"), Path("docs/e/range/x/new.md")])
    _write(tmp_path, "docs/e/range/x/a.md", "a2")
    _write(tmp_path, "docs/e/range/x/new.md", "new")

    footprint.restore()
    footprint.restore()

    assert sorted(path.name for path in old.iterdir()) == [
        "a.md",
        "run.sh",
        "untracked.tmp",
    ]
    assert (old / "a.md").read_text(encoding="utf-8") == "a1"
    assert (old / "run.sh").stat().st_mode & 0o777 == 0o755
    assert not (tmp_path / "docs/e/range").exists()
    assert footprint.paths == {Path("docs/e/x/a.md"), Path("docs/e/x/new.md")}


def test_footprint_puts_back_a_symlink_and_its_target(tmp_path: Path) -> None:
    real = _write(tmp_path, "real.md", "old")
    link = tmp_path / "link"
    link.symlink_to("real.md")
    footprint = cycle.Footprint(tmp_path)
    footprint.add([Path("link")])
    link.write_text("through", encoding="utf-8")
    link.unlink()
    link.write_text("regular", encoding="utf-8")

    footprint.restore()

    assert link.is_symlink()
    assert link.readlink() == Path("real.md")
    assert real.read_text(encoding="utf-8") == "old"


def _backup_dirs(root: Path) -> list[str]:
    return sorted(path.name for path in (root / BACKUPS).iterdir() if path.is_dir())


def _seed_backups(root: Path) -> list[Path]:
    seeded = [root / BACKUPS / f"200001{day:02d}T000000Z" for day in range(1, 13)]
    for folder in seeded:
        folder.mkdir(parents=True)
    return seeded


def test_twelve_applies_leave_the_ten_newest_backups(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Clock(dt.datetime):
        ticks = 0

        @classmethod
        def now(cls, tz=None):
            cls.ticks += 1
            return dt.datetime(2030, 1, 1, tzinfo=tz) + dt.timedelta(seconds=cls.ticks)

    # The module; `generation.apply` is the function of the same name.
    monkeypatch.setattr(
        sys.modules["rn_forge.commons.generation.apply"], "datetime", Clock
    )
    cycle.apply(root)
    backups = root / BACKUPS
    (backups / "notes").mkdir(parents=True)
    (backups / "keep.txt").write_text("keep", encoding="utf-8")
    (backups / "19990101T000000Z").write_text("a file", encoding="utf-8")
    for _ in range(12):
        cycle.apply(root)

    assert [name for name in _backup_dirs(root) if name != "notes"] == [
        f"20300101T0000{n:02d}Z" for n in range(4, 14)
    ]
    assert (backups / "notes").is_dir()
    assert (backups / "keep.txt").is_file()
    assert (backups / "19990101T000000Z").is_file()


def test_a_dry_run_and_a_failed_apply_prune_no_backup(root: Path) -> None:
    cycle.apply(root)
    seeded = _seed_backups(root)

    def boom() -> None:
        raise RuntimeError("boom")

    cycle.apply(root, dry_run=True)
    assert all(folder.is_dir() for folder in seeded)
    with pytest.raises(AppException, match="rolled back"):
        cycle.apply(root, verify=boom)
    assert all(folder.is_dir() for folder in seeded)
    cycle.apply(root)
    assert len(_backup_dirs(root)) == 10
