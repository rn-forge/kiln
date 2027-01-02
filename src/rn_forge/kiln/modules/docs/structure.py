"""Validate a docs tree against its area model and repository policy."""

from __future__ import annotations

from pathlib import Path

from pathspec.gitignore import GitIgnoreSpec
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding

from rn_forge.kiln.modules.docs import layout, links, parsed, policy
from rn_forge.kiln.modules.docs.areas import Area, load_areas
from rn_forge.kiln.modules.docs.findings import error
from rn_forge.kiln.modules.docs.mkdocs import excluded_docs
from rn_forge.kiln.modules.docs.pages import (
    content_pages,
    kebab_findings,
    shipping_pages,
)

__all__ = ["check_structure"]


def _clean_status(value: str) -> str:
    """Strip a trailing Markdown hard-line-break backslash (``accepted \\``)."""
    return value.strip().rstrip("\\").strip()


def _check_areas(areas: list[Area], docs_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for area in areas:
        if area.generated or area.nav == "include":
            continue
        target = docs_root / area.key
        if not target.is_dir():
            if not area.optional:
                findings.append(
                    error("missing-area", target, f"{area.key}/ does not exist")
                )
            continue
        for required, code in (
            ("_structure.md", "missing-structure-md"),
            ("index.md", "missing-index"),
        ):
            if not (target / required).exists():
                findings.append(error(code, target, f"{area.key}/ has no {required}"))
    return findings


def _check_naming(areas: list[Area], docs_root: Path, work: bool) -> list[Finding]:
    findings: list[Finding] = []
    policy_areas = {policy.ADRS, policy.RELEASES, layout.EPICS}

    for area in areas:
        area_dir = docs_root / area.key
        if area.generated or area.key in policy_areas or not area_dir.is_dir():
            continue
        findings.extend(kebab_findings(content_pages(area_dir)))

    findings.extend(_check_numbered_naming(docs_root))
    if work:
        findings.extend(_check_release_naming(docs_root / policy.RELEASES))
        findings.extend(_check_epic_naming(docs_root / layout.EPICS))
    return findings


def _check_numbered_naming(docs_root: Path) -> list[Finding]:
    """Every ADR named to the shape, numbered uniquely and without gaps."""
    directory = docs_root / policy.ADRS
    if not directory.is_dir():
        return []
    findings: list[Finding] = []
    numbers: list[int] = []
    for path in content_pages(directory):
        match = policy.ADR_FILE.match(path.name)
        if not match:
            findings.append(error("naming", path, f"does not match {policy.ADR_SHAPE}"))
            continue
        numbers.append(int(match.group(1)))
    if len(numbers) != len(set(numbers)):
        findings.append(
            error(
                "duplicate-number",
                directory,
                f"duplicate {policy.ADR_LABEL} numbers",
            )
        )
    width = len(str(max(numbers))) if numbers else 1
    for expected, actual in enumerate(sorted(set(numbers)), start=1):
        if expected != actual:
            findings.append(
                error(
                    "number-gap",
                    directory,
                    f"expected {expected:0{width}d}, found {actual:0{width}d}",
                )
            )
            break
    return findings


def _check_release_naming(directory: Path) -> list[Finding]:
    """Every range folder and release folder named to the shape, each release with an ``index.md``."""
    if not directory.is_dir():
        return []
    findings: list[Finding] = []
    releases: list[tuple[Path, tuple[int, int] | None]] = []
    for path in sorted(p for p in directory.iterdir() if p.is_dir()):
        found = policy.RELEASE_RANGE_DIR.match(path.name)
        if found is None:
            if path.name == "release-0":
                releases.append((path, None))
                continue
            message = f"does not match {policy.RELEASE_RANGE_SHAPE}"
            if policy.RELEASE_DIR.match(path.name):
                message += (
                    "; run task kiln:apply to move release folders into their ranges"
                )
            findings.append(error("naming", path, message))
            continue
        span = (int(found.group(1)), int(found.group(2)))
        if span != layout.epic_range(span[0]):
            findings.append(error("naming", path, f"{path.name} is not a range of ten"))
            continue
        for child in sorted(path.iterdir()):
            if child.name.startswith("."):
                continue
            if child.is_dir():
                releases.append((child, span))
            else:
                findings.append(
                    error("naming", child, "a range folder holds only release folders")
                )
    for path, span in releases:
        found = policy.RELEASE_DIR.match(path.name)
        if found is None:
            findings.append(
                error("naming", path, f"does not match {policy.RELEASE_SHAPE}")
            )
            continue
        number = int(found.group(1))
        if span is not None and number == 0:
            findings.append(error("naming", path, "belongs in releases/"))
        elif span is not None and layout.epic_range(number) != span:
            findings.append(
                error("naming", path, f"belongs in {policy.release_range_dir(number)}/")
            )
        if not (path / "index.md").exists():
            findings.append(
                error("missing-index", path, f"{policy.RELEASE_SHAPE} has no index.md")
            )
    return findings


def _check_epic_naming(directory: Path) -> list[Finding]:
    """Every range folder, epic folder and feature page named to the shape."""
    if not directory.is_dir():
        return []
    findings: list[Finding] = []
    containers: list[tuple[Path, tuple[int, int]]] = []
    for path in sorted(p for p in directory.iterdir() if p.is_dir()):
        found = layout.RANGE_DIR.match(path.name)
        if found is None:
            message = f"does not match {layout.RANGE_SHAPE}"
            if layout.EPIC_DIR.match(path.name):
                message += (
                    "; run task kiln:apply to move epic folders into their ranges"
                )
            findings.append(error("naming", path, message))
            continue
        span = (int(found.group(1)), int(found.group(2)))
        if span != layout.epic_range(span[0]):
            findings.append(error("naming", path, f"{path.name} is not a range of ten"))
            continue
        for child in sorted(path.iterdir()):
            if child.name.startswith("."):
                continue
            if child.is_dir():
                containers.append((child, span))
            else:
                findings.append(
                    error("naming", child, "a range folder holds only epic folders")
                )
    for path, span in containers:
        found = layout.EPIC_DIR.match(path.name)
        if found is None:
            findings.append(
                error("naming", path, f"does not match {layout.EPIC_SHAPE}")
            )
        elif layout.epic_range(int(found.group(1))) != span:
            findings.append(
                error(
                    "naming",
                    path,
                    f"belongs in {layout.range_dir(int(found.group(1)))}/",
                )
            )
        findings.extend(
            error("naming", page, f"does not match {layout.FEATURE_SHAPE}")
            for page in sorted(path.glob(layout.FEATURE_GLOB))
            if not layout.FEATURE_PAGE.match(page.name)
        )
    return findings


def _check_ideas(docs_root: Path) -> list[Finding]:
    """No ideas file beside the folder, and every idea page named and listed."""
    folder = docs_root / policy.IDEAS
    findings: list[Finding] = []
    moved = folder.with_suffix(".md")
    if moved.exists():
        findings.append(
            error("ideas-moved", moved, f"move it to {policy.IDEAS}/index.md")
        )
    if folder.is_dir():
        index = folder / "index.md"
        listed = _resolved_links(index) if index.exists() else set[Path]()
        for page in content_pages(folder):
            findings.extend(kebab_findings([page]))
            if page.resolve() not in listed:
                findings.append(
                    error(
                        "idea-unlisted",
                        page,
                        f"is not linked from {policy.IDEAS}/index.md",
                    )
                )
    return findings


def _check_status(docs_root: Path) -> list[Finding]:
    """Every ADR carries a status the policy allows."""
    directory = docs_root / policy.ADRS
    if not directory.is_dir():
        return []
    findings: list[Finding] = []
    for path in content_pages(directory):
        match = policy.STATUS_LINE.search(path.read_text(encoding="utf-8"))
        if not match or not policy.ADR_STATUSES.match(
            _clean_status(match.group(1)).lower()
        ):
            findings.append(
                error("status", path, "missing or invalid **Status:** line")
            )
    return findings


def _check_no_underscore_refs(
    docs_root: Path, excluded: GitIgnoreSpec, work: bool
) -> list[Finding]:
    findings: list[Finding] = []
    for path in shipping_pages(
        docs_root,
        lambda p: (
            excluded.match_file(p.relative_to(docs_root).as_posix())
            or (not work and policy.is_work_page(p, docs_root))
        ),
    ):
        findings.extend(
            error("underscore-referenced", path, f"links to {link}")
            for link in parsed.links(path.read_text(encoding="utf-8"))
            if (name := Path(link.partition("#")[0]).name).startswith("_")
            and not name.startswith("__")
        )
    return findings


def _links_in(text: str, base: Path) -> set[Path]:
    return {(base / link).resolve() for link in links.local_paths(text)}


def _resolved_links(path: Path) -> set[Path]:
    return _links_in(path.read_text(encoding="utf-8"), path.parent)


def _check_instruction_pointer(repo_root: Path, docs_root: Path) -> list[Finding]:
    """Require each instruction file to link the docs index and structure rules.

    Only the text of kiln's block is read.
    """
    present = [
        repo_root / name
        for name in policy.INSTRUCTION_FILES
        if (repo_root / name).exists()
    ]
    if not present:
        return [
            error(
                "missing-instruction-file",
                repo_root,
                "no instruction file: expected one of "
                f"{', '.join(policy.INSTRUCTION_FILES)}",
            )
        ]

    wanted = {(docs_root / name).resolve() for name in ("_structure.md", "index.md")}
    message = (
        f"kiln's block does not link both {docs_root.name}/_structure.md "
        f"and {docs_root.name}/index.md"
    )
    findings: list[Finding] = []
    for path in present:
        text = policy.INSTRUCTION_BLOCK.extract(path.read_text(encoding="utf-8")) or ""
        if not wanted <= _links_in(text, path.parent):
            findings.append(error("missing-docs-pointer", path, message))
    return findings


def check_structure(
    repo_root: str | Path, docs_root: str | Path, *, work: bool = True
) -> list[Finding]:
    """Run every structure check, returning the findings in reporting order.

    Args:
        repo_root: The repository root, where the instruction files live.
        docs_root: The docs tree, normally ``<repo_root>/docs``.
        work: Whether the work-item pages are checked.
    """
    repo_root = Path(repo_root)
    docs_root = Path(docs_root)
    try:
        areas = load_areas(docs_root, work=work)
    except AppException as exc:
        return [error("areas-manifest", docs_root, str(exc))]

    excluded = excluded_docs(repo_root / "mkdocs.yml")
    return [
        *_check_areas(areas, docs_root),
        *_check_naming(areas, docs_root, work),
        *(_check_ideas(docs_root) if work else []),
        *_check_status(docs_root),
        *_check_no_underscore_refs(docs_root, excluded, work),
        *_check_instruction_pointer(repo_root, docs_root),
    ]
