"""The guides and runbooks, kiln's own and the ones it renders."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.kiln.constants import ArchetypeName

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.docs
RUNBOOK = ROOT / "docs/runbooks/cutover.md"
STEPS = (
    "Build the reference",
    "Format first",
    "Branch",
    "Bring the files over",
    "Read the diff file by file",
    "Record a verdict",
    "Land the absorb stories",
    "Rebuild the reference and re-run the overlay",
    "Reconcile and gate",
    "Commit in groups, docs first",
    "Merge",
)
SNAPSHOTS = ROOT / "tests/fixtures/snapshots"
PAGES = sorted(
    page
    for base in (ROOT, *SNAPSHOTS.iterdir())
    for folder in ("docs/guides", "docs/runbooks")
    for page in base.glob(f"{folder}/*.md")
)
CODE = re.compile(r"^ *```[^\n]*\n(.*?)^ *```|`([^`]+)`", re.MULTILINE | re.DOTALL)
TASK_VERB = re.compile(r"(?:^|[\s;&(])task ([a-z][\w:-]*)", re.MULTILINE)


def _known_verbs() -> set[str]:
    known = {"release:evidence"}  # no snapshot switches it on
    for base in (ROOT, *SNAPSHOTS.iterdir()):
        root = DocumentUtils.read_document(base / "Taskfile.yml")
        known.update(root["tasks"])
        for namespace, path in root["includes"].items():
            included = DocumentUtils.read_document(base / path)
            known.update(f"{namespace}:{name}" for name in included["tasks"])
    return known


def _unknown_verbs(text: str, known: set[str]) -> list[str]:
    return [
        verb
        for match in CODE.finditer(text)
        for verb in TASK_VERB.findall(match[1] or match[2])
        if verb not in known
    ]


def _text() -> str:
    return RUNBOOK.read_text(encoding="utf-8")


def _flat() -> str:
    return " ".join(_text().split())


def test_cutover_runbook_has_its_steps_in_order() -> None:
    text = _text()

    assert text.startswith("# Cutting a repository over to kiln")
    found = re.findall(r"^(\d+)\. \*\*(.+?)\.?\*\*", text, re.MULTILINE)
    assert len(found) == len(STEPS)  # mdformat numbers every item `1.`
    for (_, heading), expected in zip(found, STEPS, strict=True):
        assert heading.replace("`", "").startswith(expected)


def test_runbook_has_no_init() -> None:
    text = _text()

    for absent in ("kiln init", "backups/"):
        assert absent not in text
    for present in (
        "kiln new",
        "kiln diff --old",
        "byte-for-byte",
        "own cutover story",
        "ADR-0019",
    ):
        assert present in text, present


def test_cutover_runbook_has_the_loss_table() -> None:
    assert "| File | What is lost | Verdict | Where it went |" in _text()


def test_cutover_runbook_is_listed_in_the_index() -> None:
    index = (ROOT / "docs/runbooks/index.md").read_text(encoding="utf-8")

    assert "](cutover.md)" in index


def test_runbook_names_migrate() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    assert ArchetypeName.NODE_LIB in text
    assert "nx migrate" in text
    assert "pnpm audit" in text


def test_runbook_pins_prettier_and_the_standard_records_the_revision() -> None:
    assert "prettier@~3.9.10" in _flat()
    assert "Revised 2026-11-09:" in _folded("docs/reference/standard-repo.md")


def _folded(page: str) -> str:
    return " ".join((ROOT / page).read_text(encoding="utf-8").split())


def test_runbook_documents_the_library_step() -> None:
    text = _folded("docs/runbooks/creating-a-repo.md")
    for needle in (
        "nx g @nx/angular:library",
        "--publishable",
        "pnpm exec nx lint <n> --fix",
        "@angular/common",
        "@nx/dependency-checks",
    ):
        assert needle in text, needle
    assert not re.search(r"node-lib` \*\(deferred\)\*", text)


def test_runbook_regenerates_the_nav() -> None:
    flat = _flat()
    start = flat.index("**Bring the files over.**")
    end = flat.index("**Read the diff file by file.**")
    step = flat[start:end]

    assert "mkdocs.yml" in step
    assert "task docs:generate" in step
    assert "`nav` is a derived region" in step


def test_the_board_says_acceptance_is_tests() -> None:
    flat = " ".join((ROOT / "docs/specs/index.md").read_text(encoding="utf-8").split())

    for needle in (
        "Every acceptance item a script can check is a test, so "
        "`task validate` is the whole scripted check",
        "with no spec ID in its name, docstring or comments",
        "holds only what needs the owner's judgement",
        "never holds a shell script",
        "no column-aligned comments",
    ):
        assert needle in flat


def test_docs_name_no_adopt_prompt() -> None:
    docs = ROOT / "docs"
    skipped = {docs / d for d in ("specs", "plans", "adr", "releases")}
    for page in docs.rglob("*.md"):
        if any(parent in skipped for parent in page.parents):
            continue
        text = page.read_text(encoding="utf-8")
        assert "--name adopt" not in text, page
        assert "adopt prompt" not in text, page
    assert not (docs / "runbooks/adopting-a-repo.md").exists()
    for name in ("docs/runbooks/index.md", "mkdocs.yml"):
        assert "adopting-a-repo" not in (ROOT / name).read_text(encoding="utf-8")


def test_cutover_step_8_keeps_its_gate() -> None:
    flat = _flat()
    for present in (
        "Reconcile and gate",
        "task validate",
        "KILN_DOCTOR_FULL=1 task validate",
        "task kiln:apply",
    ):
        assert present in flat, present
    assert "--name adopt" not in flat


def test_runbook_drops_the_standard_exclude() -> None:
    flat = _flat()
    start = flat.index("**Bring the files over.**")
    end = flat.index("**Read the diff file by file.**")
    step = flat[start:end]

    # The file starts from the reference's copy, which has no
    # `exclude`, so the step names the file, not the key.
    assert ".mdformat.toml" in step
    assert "starts from the reference's copy" in step


def test_kiln_s_releasing_steps_say_how_to_read_the_ledger() -> None:
    text = (ROOT / "docs/runbooks/releasing-repo.md").read_text(encoding="utf-8")

    for needle in ("### Removing a migration", "gh api", ".metadata.migrations"):
        assert needle in text, needle


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_documented_task_verbs_are_rendered(page: Path) -> None:
    assert not _unknown_verbs(page.read_text(encoding="utf-8"), _known_verbs())


def test_the_task_verb_check_catches_an_unknown_verb() -> None:
    assert _unknown_verbs("`task kiln:nope`", _known_verbs()) == ["kiln:nope"]


def test_the_procedures_make_no_retired_claim() -> None:
    for page in PAGES:
        text = page.read_text(encoding="utf-8")
        flat = " ".join(text.split())
        for retired in (
            "tests/fixtures/golden",
            "Until `kiln apply` exists",
            "rn-forge-kiln` pin",
        ):
            assert retired not in flat, (page, retired)
        for match in CODE.finditer(text):
            fence = match[1] or ""
            assert not re.search(r"^\s*kiln (apply|diff)\b", fence, re.M), page
        if page.name in ("development.md", "recovering-from-drift.md"):
            assert "`kiln apply`" not in flat, page


def test_the_upgrade_runbook_is_listed_in_the_index() -> None:
    page = ROOT / "docs/runbooks/upgrading-a-repo.md"
    index = (ROOT / "docs/runbooks/index.md").read_text(encoding="utf-8")

    assert "](upgrading-a-repo.md)" in index
    text = page.read_text(encoding="utf-8")
    for needle in ("task kiln:upgrade -- <ref>", "FORCE=1", "task kiln:pin"):
        assert needle in text, needle
