"""`kiln doctor`: one report across modules, and ownership."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tests.conftest import IGNORE, MISSING_REQUIRED, canonical_config, run_check
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.runtime.console import OutputMode, console

from rn_forge.kiln import checks
from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.commands.doctor import doctor
from rn_forge.kiln.commands import output
from rn_forge.kiln.commands.doctor import full as doctor_full
from rn_forge.kiln.composition import cycle
from rn_forge.kiln.modules.core.checks.generated import digest
from rn_forge.kiln.modules.python import bans
from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH
from rn_forge.kiln.composition.manager import load as load_config


@pytest.fixture
def copy(rendered_copy: Callable[..., Path], monkeypatch: pytest.MonkeyPatch) -> Path:
    """A writable copy of the rendered `python-app` repo."""
    root = rendered_copy(ArchetypeName.PYTHON_APP, "copy")
    monkeypatch.chdir(root)
    yield root
    console.set_mode(OutputMode.PLAIN)


def _edit(root: Path, relative: str, change: Callable[[str], str]) -> None:
    path = root / relative
    text = path.read_text(encoding="utf-8")
    edited = change(text)
    assert edited != text, relative
    path.write_text(edited, encoding="utf-8")


def _reseed(root: Path, relative: str) -> None:
    """Record *relative*'s current content as its committed hash, so only the
    check under test sees the edit."""
    state_path = root / ".rn-forge" / "kiln" / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    text = (root / relative).read_text(encoding="utf-8", newline="")
    for entry in state["entries"].values():
        if entry["path"] == relative and entry["kind"] == "managed":
            entry["content_hash"] = digest(text)
    state_path.write_text(json.dumps(state), encoding="utf-8")


def _forget(root: Path, relative: str) -> None:
    """Delete *relative*'s entries from the committed state."""
    state_path = root / ".rn-forge" / "kiln" / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["entries"] = {
        key: entry
        for key, entry in state["entries"].items()
        if entry["path"] != relative
    }
    state_path.write_text(json.dumps(state), encoding="utf-8")


def _break_generated(root: Path) -> None:
    _edit(root, "Taskfile.yml", lambda text: text + "\n# edit\n")


def _break_deps(root: Path) -> None:
    (root / "pyproject.toml").write_text(
        MISSING_REQUIRED
        + '\n[tool.ruff.lint.per-file-ignores]\n"tests/*" = ["TID251"]\n'
        '"scripts/**" = ["TID251"]\n',
        encoding="utf-8",
    )


def _break_bans(root: Path) -> None:
    _edit(root, "pyproject.toml", lambda text: re.sub(r',?\s*"TID251"', "", text))


def _break_layout(root: Path) -> None:
    _edit(
        root,
        CONFIG_PATH.as_posix(),
        lambda text: text.replace(
            "# includes = []",
            'includes = [{ namespace = "own", taskfile = "tasks/own.yml" }]',
            1,
        ),
    )
    _canonical(root)


def _break_entrypoint(root: Path) -> None:
    _edit(
        root,
        ".github/workflows/ci.yml",
        lambda text: text.replace("run: task ci:validate", "run: uv sync", 1),
    )
    _reseed(root, ".github/workflows/ci.yml")


def _break_pins(root: Path) -> None:
    extra = root / ".github" / "workflows" / "extra.yml"
    extra.write_text(
        "jobs:\n  a:\n    permissions: {}\n    steps:\n      - uses: actions/checkout@v4 # v4\n",
        encoding="utf-8",
    )


def _canonical(root: Path) -> None:
    """Re-render the edited config, so only the break under test shows."""
    canonical_config(root)


def _break_hooks(root: Path) -> None:
    _edit(
        root,
        CONFIG_PATH.as_posix(),
        lambda text: text.replace(
            "# setup = []", 'setup = ["./.github/actions/ghost"]', 1
        ),
    )
    _canonical(root)


def _break_structure(root: Path) -> None:
    _edit(root, "docs/_areas.yml", lambda text: text + "  - key: ghost\n")


def _break_derived(root: Path) -> None:
    (root / "docs" / "guides" / "brand-new.md").write_text("# New\n", encoding="utf-8")


def _break_site(root: Path) -> None:
    _edit(root, "docs/index.md", lambda text: text + "\n[x](missing.md)\n")


def _break_quality(root: Path) -> None:
    _break_site(root)
    _edit(
        root,
        "pyproject.toml",
        lambda text: re.sub(r'\s*"rn-forge-commons[^"]*",?', "", text),
    )
    # The bans follow the declared floors; keep the ownership scope clean.
    bans.reconcile(root, load_config(root))


def _break_pin(root: Path) -> None:
    _edit(
        root,
        CONFIG_PATH.as_posix(),
        lambda text: re.sub(
            r"^track = .*\n",
            "",
            re.sub(r'ref = "[0-9a-f]{40}"', 'ref = "v0.0.0"', text),
            flags=re.M,
        ),
    )
    _canonical(root)


def _break_comments(root: Path) -> None:
    _edit(
        root,
        CONFIG_PATH.as_posix(),
        lambda text: re.sub(
            r"^# One of: ", "# One of (old): ", text, count=1, flags=re.M
        ),
    )


BREAKS: dict[str, tuple[Callable[[Path], None], str]] = {
    "generated": (_break_generated, "artifact."),
    "kiln-pin": (_break_pin, "kiln.pin"),
    "config-comments": (_break_comments, "config-comments"),
    "rn-forge-deps": (_break_deps, "deps."),
    "banned-api": (_break_bans, "banned-api."),
    "task-layout": (_break_layout, "taskgraph."),
    "ci-entrypoint": (_break_entrypoint, "ci.entrypoint"),
    "ci-pins": (_break_pins, "ci.unpinned"),
    "ci-hooks": (_break_hooks, "ci.hook-missing"),
    "docs-structure": (_break_structure, "docs."),
    "docs-generate": (_break_derived, "docs.nav-stale"),
    ArchetypeName.DOCS_SITE: (_break_site, "docs.broken-link"),
}


# The three docs checks read one tree and overlap: a broken link or a page
# outside the nav is reported by more than one of them.
DOCS = frozenset({"docs-structure", "docs-generate", ArchetypeName.DOCS_SITE})
QUALITY = frozenset(
    {
        "config-comments",
        "rn-forge-deps",
        "ci-entrypoint",
        "ci-pins",
        "docs-structure",
        "docs-generate",
        ArchetypeName.DOCS_SITE,
    }
)


# `workspace-ci` and `nx-version` read a python-lib or a node-lib only; their own
# test files break them, and this python-app copy never fires it.
LIB_ONLY = frozenset({"workspace-ci", "nx-version"})

# `release-evidence` reads a repo that turns its switch on, which re-renders
# CI; its own test file breaks it.
SWITCHED = frozenset({"release-evidence"})


def test_every_registered_check_has_a_break() -> None:
    assert set(BREAKS) | LIB_ONLY | SWITCHED == set(checks.names())


@pytest.mark.parametrize(
    "name", [n for n in checks.names() if n not in LIB_ONLY | SWITCHED]
)
def test_each_check_reports_only_its_own_code(copy: Path, name: str) -> None:
    breaker, prefix = BREAKS[name]
    assert checks.run(copy) == []
    breaker(copy)

    own = run_check(name, copy)
    assert any(f.is_error and f.code.startswith(prefix) for f in own), [
        str(f) for f in own
    ]
    if name in QUALITY:
        # an ownership run skips a quality check
        assert checks.run(copy, scope="ownership") == []
        assert any(f.is_error and f.code.startswith(prefix) for f in checks.run(copy))

    for other in checks.names():
        if other != name and not (name in DOCS and other in DOCS):
            errors = [f for f in run_check(other, copy) if f.is_error]
            assert errors == [], (other, [str(f) for f in errors])


def test_full_on_a_fresh_repo_exits_0(copy: Path) -> None:
    assert doctor_full(copy) == []
    doctor([copy], full=True)


def test_full_reports_a_stale_artifact(copy: Path) -> None:
    _edit(
        copy,
        CONFIG_PATH.as_posix(),
        lambda text: text.replace("# sonar = true", "sonar = false"),
    )
    stale = [f for f in doctor_full(copy) if f.code == "artifact.stale"]
    changed = {c.path for c in cycle.plan(copy).changes if c.action.value == "update"}
    assert changed
    assert changed <= {f.path for f in stale}
    with pytest.raises(AppException):
        doctor([copy], full=True)


def test_warnings_alone_exit_0_for_one_repo(
    copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def warn(config: object, root: Path) -> list[Finding]:
        return [Finding("stub.warn", Severity.WARNING, "only a warning")]

    monkeypatch.setattr(checks, "CHECKS", (checks.Check("stub", "core", warn),))
    doctor([copy])


def test_json_finding_carries_the_pins_line(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _break_pins(copy)
    with pytest.raises(AppException):
        doctor([copy], json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    (item,) = (
        i
        for i in payload["findings"]
        if i["code"] == "ci.unpinned" and i["path"] == ".github/workflows/extra.yml"
    )
    assert item["line"] == 5


def test_json_finding_details_default_to_an_empty_mapping(
    copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def warn(config: object, root: Path) -> list[Finding]:
        return [
            Finding("stub.a", Severity.WARNING, "with", details={"k": "v"}),
            Finding("stub.b", Severity.WARNING, "without"),
        ]

    monkeypatch.setattr(checks, "CHECKS", (checks.Check("stub", "core", warn),))
    doctor([copy], json=True)
    items = json.loads(capsys.readouterr().out)["findings"]
    assert [i["details"] for i in items] == [{"k": "v"}, {}]
    assert [i["severity"] for i in items] == ["warning", "warning"]


def test_json_lists_every_finding_in_module_order(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _break_generated(copy)  # core
    _break_pins(copy)  # cicd, listed after docs by the archetype
    _break_derived(copy)  # docs
    with pytest.raises(AppException):
        doctor([copy], json=True)

    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    items = payload["findings"]
    assert items
    assert all(
        set(item) == {"code", "severity", "message", "path", "line", "details"}
        for item in items
    )
    assert all(isinstance(item["severity"], str) for item in items)

    codes = [item["code"] for item in items]
    assert codes.index("artifact.drift") < codes.index("docs.nav-stale")
    assert codes.index("docs.nav-stale") < codes.index("ci.unpinned")


def test_apply_fails_on_an_error_finding(
    copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(config: object, root: Path) -> list[Finding]:
        return [Finding("stub.error", Severity.ERROR, "an error")]

    monkeypatch.setattr(checks, "CHECKS", (checks.Check("stub", "core", fail),))
    with pytest.raises(AppException, match=r"check\(s\) failed"):
        apply()


def test_seeded_edits_and_deletions_are_silent(copy: Path) -> None:
    _edit(copy, "README.md", lambda text: text + "\nmy own words\n")
    (copy / "src" / "python_app" / "commands" / "hello.py").unlink()
    for findings in (checks.run(copy), doctor_full(copy)):
        assert [
            str(f)
            for f in findings
            if f.path in {"README.md", "src/python_app/commands/hello.py"}
        ] == []
        assert findings == []


def test_repository_owned_pyproject_and_layout_are_silent(
    copy: Path,
) -> None:
    _edit(
        copy,
        "pyproject.toml",
        lambda text: text.replace(
            'typeCheckingMode = "strict"', 'typeCheckingMode = "basic"'
        ),
    )
    (copy / "NOTES.txt").write_text("notes\n", encoding="utf-8")
    (copy / "tests").rename(copy / "test")
    assert checks.run(copy) == []


def test_quality_checks_run_by_default(copy: Path) -> None:
    _break_quality(copy)
    assert checks.run(copy, scope="ownership") == []
    assert {"docs.broken-link", "deps.required-missing"} <= {
        f.code for f in checks.run(copy)
    }
    assert run_check(ArchetypeName.DOCS_SITE, copy)
    assert run_check("rn-forge-deps", copy)


def test_a_sibling_under_rn_forge_is_ignored(copy: Path) -> None:
    before = ([str(f) for f in checks.run(copy)], [str(f) for f in doctor_full(copy)])
    sibling = copy / ".rn-forge" / "other"
    sibling.mkdir()
    (sibling / "state.json").write_text("{not json", encoding="utf-8")
    after = ([str(f) for f in checks.run(copy)], [str(f) for f in doctor_full(copy)])
    assert after == before


def test_managed_drift_still_reported(copy: Path) -> None:
    _break_generated(copy)
    assert "artifact.drift" in {f.code for f in checks.run(copy)}
    _edit(copy, "Taskfile.yml", lambda text: text.replace("\n# edit\n", ""))
    (copy / "tasks" / "quality.yml").unlink()
    missing = [f for f in checks.run(copy) if f.code == "artifact.missing"]
    assert [f.path for f in missing] == ["tasks/quality.yml"]


@pytest.mark.parametrize(
    ("code", "path"),
    [
        ("artifact.conflict", ".editorconfig"),
        ("artifact.drift", "Taskfile.yml"),
        ("artifact.missing", "tasks/quality.yml"),
    ],
)
def test_full_reports_every_blocking_action(
    copy: Path, capsys: pytest.CaptureFixture[str], code: str, path: str
) -> None:
    if code == "artifact.conflict":
        _forget(copy, path)
    elif code == "artifact.drift":
        _break_generated(copy)
    else:
        (copy / path).unlink()
    with pytest.raises(AppException):
        doctor([copy], full=True, json=True)

    items = json.loads(capsys.readouterr().out)["findings"]
    assert [i["path"] for i in items if i["code"] == code] == [path]


def test_malformed_config_still_errors(copy: Path) -> None:
    (copy / ".rn-forge" / "kiln" / "config.toml").write_text(
        "not = [valid", encoding="utf-8"
    )
    with pytest.raises(AppException, match="config"):
        checks.run(copy)


@pytest.fixture
def fleet(copy: Path, tmp_path: Path) -> Path:
    """Three repos (`clean`, `warned`, `broken`) and a non-kiln `plain` dir under
    one working directory, so the paths given are short and relative."""
    base = tmp_path / "fleet"
    base.mkdir()
    for name in ("clean", "warned", "broken"):
        shutil.copytree(copy, base / name, ignore=IGNORE)
    _break_generated(base / "broken")
    (base / "plain").mkdir()
    return base


def _warn_only(monkeypatch: pytest.MonkeyPatch, repo_name: str) -> None:
    real = checks.run

    def run(root: Path, only: str | None = None) -> list[Finding]:
        findings = real(root, only)
        if root.name == repo_name:
            findings.append(Finding("stub.warn", Severity.WARNING, "only a warning"))
        return findings

    monkeypatch.setattr(checks, "run", run)


def test_table_has_one_row_per_repo(
    fleet: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(fleet)
    doctor([Path("clean"), Path("warned")], all=True)
    out = capsys.readouterr().out
    lines = [line for line in out.splitlines() if "│" in line or "┃" in line]
    assert any(
        "repo" in line and "errors" in line and "warnings" in line for line in lines
    )
    rows = [line for line in lines if "clean" in line or "warned" in line]
    assert len(rows) == 2
    assert [("clean" in row) for row in rows] == [True, False]


def test_more_than_one_path_needs_all(fleet: Path) -> None:
    with pytest.raises(AppException, match="--all"):
        doctor([fleet / "clean", fleet / "warned"])


def test_single_path_json_is_unchanged(
    fleet: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    doctor([fleet / "clean"], json=True)
    assert json.loads(capsys.readouterr().out) == {"findings": []}


def test_json_attributes_findings(
    fleet: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(fleet)
    with pytest.raises(AppException):
        doctor([Path("broken"), Path("clean")], all=True, json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert [repo["path"] for repo in payload["repos"]] == ["broken", "clean"]
    broken, clean = payload["repos"]
    assert clean["findings"] == []
    assert "artifact.drift" in {item["code"] for item in broken["findings"]}
    assert all(
        set(item) == {"code", "severity", "message", "path", "line", "details"}
        for item in broken["findings"]
    )
    errors = sum(i["severity"] == "error" for i in broken["findings"])
    assert payload["summary"] == {"repos": 2, "errors": errors, "warnings": 0}


def test_a_non_kiln_path_is_its_own_error(
    fleet: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(fleet)
    with pytest.raises(AppException):
        doctor([Path("plain"), Path("broken")], all=True, json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    plain, broken = payload["repos"]
    assert [i["code"] for i in plain["findings"]] == ["config.load"]
    assert plain["findings"][0]["severity"] == "error"
    assert plain["findings"][0]["message"]
    assert "artifact.drift" in {i["code"] for i in broken["findings"]}


def test_full_runs_per_repo(fleet: Path) -> None:
    doctor([fleet / "clean", fleet / "warned"], all=True, full=True)


@pytest.mark.parametrize("order", [("clean", "broken"), ("broken", "clean")])
def test_exit_is_order_independent(fleet: Path, order: tuple[str, str]) -> None:
    with pytest.raises(AppException):
        doctor([fleet / name for name in order], all=True)


def test_three_repos_clean_warnings_errors(
    fleet: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(fleet)
    _warn_only(monkeypatch, "warned")
    with pytest.raises(AppException):
        doctor([Path("clean"), Path("warned"), Path("broken")], all=True, json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    counts = {
        repo["path"]: (
            sum(i["severity"] == "error" for i in repo["findings"]),
            sum(i["severity"] == "warning" for i in repo["findings"]),
        )
        for repo in payload["repos"]
    }
    assert counts["clean"] == (0, 0)
    assert counts["warned"] == (0, 1)
    assert counts["broken"][0] >= 1
    assert payload["summary"]["repos"] == 3
    assert payload["summary"]["warnings"] == 1
    assert payload["summary"]["errors"] == counts["broken"][0]


def test_warnings_alone_exit_0_across_repos(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _warn_only(monkeypatch, "warned")
    doctor([fleet / "clean", fleet / "warned"], all=True)


def _severity_lines(text: str, severity: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith(f"{severity}: ")]


@pytest.mark.parametrize("every", [False, True], ids=["one-path", "all"])
def test_doctor_tells_a_warning_from_an_error(
    copy: Path,
    every: bool,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _break_generated(copy)
    _warn_only(monkeypatch, "copy")
    capsys.readouterr()

    with pytest.raises(AppException):
        doctor([copy], all=every)

    captured = capsys.readouterr()
    assert len(_severity_lines(captured.err, "error")) == 1
    assert len(_severity_lines(captured.err, "warning")) == 1


@pytest.mark.parametrize("every", [False, True], ids=["one-path", "all"])
def test_a_warning_alone_does_not_fail_doctor(
    copy: Path, every: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    _warn_only(monkeypatch, "copy")

    doctor([copy], all=every)


def test_a_named_release_is_not_counted_as_a_warning(
    rendered_copy: Callable[..., Path], capsys: pytest.CaptureFixture[str]
) -> None:
    roots = [rendered_copy(ArchetypeName.PYTHON_TOOL, name) for name in ("a", "b")]
    for root in roots:
        path = root / CONFIG_PATH
        document = DocumentUtils.read_document(path)
        document["kiln"]["track"] = "v0.0.1"
        DocumentUtils.write_document(path, document)
        _canonical(root)
    capsys.readouterr()  # the shared build may have printed
    doctor(roots, all=True, json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert payload["summary"]["warnings"] == 0
    for repo in payload["repos"]:
        assert "kiln.release" in {item["code"] for item in repo["findings"]}


def test_bare_doctor_reports_the_quality_checks(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _break_quality(copy)
    assert {"docs.broken-link", "deps.required-missing"} <= {
        f.code for f in checks.run(copy)
    }
    with pytest.raises(AppException):
        doctor([copy], json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    codes = {item["code"] for item in payload["findings"]}
    assert {"docs.broken-link", "deps.required-missing"} <= codes


def test_the_ownership_scope_skips_them(copy: Path) -> None:
    _break_quality(copy)
    assert checks.run(copy, scope="ownership") == []
    _break_generated(copy)
    assert "artifact.drift" in {f.code for f in checks.run(copy, scope="ownership")}


def test_apply_does_not_fail_on_them(copy: Path) -> None:
    _break_quality(copy)
    output.fail_on_errors(copy)
    apply()
    _break_generated(copy)
    with pytest.raises(AppException, match=r"check\(s\) failed"):
        output.fail_on_errors(copy)


def test_fail_on_errors_ignores_a_kept_path(copy: Path) -> None:
    _break_generated(copy)
    drifted = {f.path for f in checks.run(copy, scope="ownership") if f.is_error}
    assert drifted
    output.fail_on_errors(copy, keep=frozenset(str(p) for p in drifted))


def test_full_includes_them_and_the_render_findings(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _edit(
        copy,
        CONFIG_PATH.as_posix(),
        lambda text: text.replace("# sonar = true", "sonar = false"),
    )
    _break_quality(copy)
    with pytest.raises(AppException):
        doctor([copy], full=True, json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    codes = {item["code"] for item in payload["findings"]}
    assert {"artifact.stale", "docs.broken-link", "deps.required-missing"} <= codes


def test_all_includes_them(fleet: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _break_site(fleet / "clean")
    with pytest.raises(AppException):
        doctor([fleet / "clean", fleet / "warned"], all=True, json=True)
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    first, second = payload["repos"]
    assert "docs.broken-link" in {item["code"] for item in first["findings"]}
    assert second["findings"] == []


def test_invalid_state_is_an_app_exception(copy: Path) -> None:
    (copy / ".rn-forge" / "kiln" / "state.json").write_text("{", encoding="utf-8")
    with pytest.raises(AppException, match=r"state\.json") as raised:
        checks.run(copy)
    assert not isinstance(raised.value, json.JSONDecodeError)


def test_doctor_needs_no_pyyaml(copy: Path) -> None:
    def run(prelude: str) -> subprocess.CompletedProcess[str]:
        code = f"import sys; {prelude}from rn_forge.kiln.main import app; app()"
        return subprocess.run(
            [sys.executable, "-c", code, "doctor"],
            cwd=copy,
            capture_output=True,
            text=True,
            check=False,
        )

    assert any((copy / ".github" / "workflows").glob("*.yml"))
    plain = run("")
    blocked = run("sys.modules['yaml'] = None; ")
    assert blocked.returncode == plain.returncode
    assert "yaml" not in blocked.stderr


def test_doctor_reports_an_unpinned_kiln(
    repo, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo()
    # a bare config fails other checks; only the pin finding matters here
    with pytest.raises(AppException):
        doctor([root], json=True)
    codes = [f["code"] for f in json.loads(capsys.readouterr().out)["findings"]]
    assert "kiln.pin-missing" in codes


def test_root_and_command_json_print_the_same(
    copy: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    from rn_forge.kiln import main

    outputs: list[str] = []
    for argv in (["--json", "doctor", str(copy)], ["doctor", "--json", str(copy)]):
        code = main.app(argv)
        outputs.append(capfd.readouterr().out)
        assert code == 0
        console.set_mode(OutputMode.PLAIN)
    assert outputs[0] == outputs[1]
    json.loads(outputs[0])


def test_quiet_and_json_at_different_levels_are_rejected(
    copy: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    from rn_forge.kiln import main

    code = main.app(["--quiet", "doctor", "--json", str(copy)])

    assert code == 2
    assert capfd.readouterr().out == ""


def test_doctor_reports_stale_config_comments(
    copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _break_comments(copy)
    with pytest.raises(AppException):
        doctor([copy], json=True)
    codes = [i["code"] for i in json.loads(capsys.readouterr().out)["findings"]]
    assert "config-comments" in codes

    capsys.readouterr()
    apply()
    capsys.readouterr()
    doctor([copy], json=True)
    codes = [i["code"] for i in json.loads(capsys.readouterr().out)["findings"]]
    assert "config-comments" not in codes


@pytest.mark.parametrize("repos", [1, 2])
def test_doctor_prints_the_code_of_each_finding(
    copy: Path,
    rendered_copy: Callable[..., Path],
    repos: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    paths = [copy]
    if repos == 2:
        paths.append(rendered_copy(ArchetypeName.PYTHON_APP, "other"))
    for path in paths:
        _break_generated(path)
    capsys.readouterr()

    with pytest.raises(AppException):
        doctor(paths, all=repos > 1)

    captured = capsys.readouterr()
    assert ": [artifact.drift] " in " ".join((captured.out + captured.err).split())


def test_a_full_run_names_the_command_for_a_blocking_change(copy: Path) -> None:
    _forget(copy, ".editorconfig")
    (finding,) = [f for f in doctor_full(copy) if f.path == ".editorconfig"]
    assert finding.code == "artifact.conflict"
    command = re.findall(r"`(task kiln:apply -- [^`]+)`", finding.message)
    assert command, finding.message
    words = shlex.split(command[0])

    apply(force=words[4::2])

    assert [f for f in doctor_full(copy) if f.path == ".editorconfig"] == []


def test_this_repository_passes_paths_to_apply() -> None:
    tasks = DocumentUtils.read(
        Path(__file__).resolve().parents[1] / "tasks" / "kiln.yml"
    )
    commands = tasks["tasks"]["apply"]["cmds"]
    assert any("{{.CLI_ARGS}}" in command for command in commands)
