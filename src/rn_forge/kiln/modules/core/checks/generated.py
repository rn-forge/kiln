"""`generated` — the working tree still matches the committed state baseline.

This check never renders: it checks the committed `.rn-forge/kiln/state.json`
against the bytes on disk. It cannot see whether a *newer* kiln would render
something different — that is `kiln doctor`'s job, not this one's.

Three artifact kinds; two are checked:

- `managed` — the whole file is kiln's. Its SHA-256 must equal the recorded one.
- `block`   — kiln owns a fenced region inside a repo-owned file. The region
              must be present and its body's SHA-256 must equal the recorded one.
- `seeded`  — kiln wrote the file once and never touches it again. Neither its
              content nor its presence is checked.
"""

from __future__ import annotations

from pathlib import Path

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.blocks import HTML_COMMENT, ManagedBlock
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.fs.hashing import ContentHash

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.constants import NO_APPEND, STATE_PATH
from rn_forge.kiln.modules.core import umbrella
from rn_forge.kiln.modules.core.derived import managed_digest
from rn_forge.kiln.utils.advice import force_command

__all__ = ["CODE", "NAME", "block_body", "check", "digest"]

NAME = "generated"
CODE = "artifact"


def digest(content: str) -> str:
    """The hash kiln records for an artifact's content (a block's body, for a block)."""
    return ContentHash.of(content)


def block_body(text: str, begin_marker: str) -> str | None:
    """The body of the block *begin_marker* opens, or None if the block is absent.

    Read exactly as the generation engine reads it, so a freshly applied block
    hashes equal.

    Raises:
        AppException: The block's markers are malformed.
    """
    indent = begin_marker[: len(begin_marker) - len(begin_marker.lstrip())]
    marker = begin_marker.strip()
    if marker.startswith(HTML_COMMENT):
        name = marker.removeprefix(HTML_COMMENT).removesuffix("-->").strip()
        block = ManagedBlock(
            name.removeprefix("BEGIN").strip(), comment=HTML_COMMENT, indent=indent
        )
    else:
        name = marker.removeprefix("#").strip()
        block = ManagedBlock(name.removeprefix("BEGIN").strip(), indent=indent)
    return block.extract(text)


def _error(message: str, path: str) -> Finding:
    return Finding(f"{CODE}.drift", Severity.ERROR, message, path=path)


def _restore(path: str) -> str:
    return f"restore it with `{force_command(path)}`"


def _overwrite(path: str) -> str:
    return (
        f"revert the edit, or overwrite it with `{force_command(path)}`, "
        "which discards the edit"
    )


def _check_managed(root: Path, entry: dict[str, object]) -> list[Finding]:
    relative = str(entry["path"])
    path = root / relative
    if not path.exists():
        return [
            Finding(
                f"{CODE}.missing",
                Severity.ERROR,
                f"managed artifact is missing — {_restore(relative)}",
                path=relative,
            )
        ]
    try:
        actual = managed_digest(relative, _read(path))
    except AppException as malformed:
        return [
            _error(f"managed artifact is malformed — {malformed.message}", relative)
        ]
    if actual != entry["content_hash"]:
        return [
            _error(
                f"managed artifact has drifted from the committed state "
                f"({actual} != {entry['content_hash']}) — {_overwrite(relative)}",
                relative,
            )
        ]
    return []


def _check_block(root: Path, key: str, entry: dict[str, object]) -> list[Finding]:
    relative = str(entry["path"])
    path = root / relative
    begin = str(entry["begin_marker"])
    if not path.exists():
        return [
            Finding(
                f"{CODE}.missing",
                Severity.ERROR,
                f"file holding managed block {key!r} is missing — {_restore(relative)}",
                path=relative,
            )
        ]
    try:
        text = _read(path)
        body = block_body(text, begin)
    except AppException as malformed:
        return [
            _error(
                f"managed block {begin!r} is malformed — {malformed.message}", relative
            )
        ]
    if body is None:
        advice = _restore(relative)
        if relative in NO_APPEND and text.strip():
            # kiln cannot append here, so `--force` needs the markers first.
            advice = (
                f"put `{begin.strip()}` and `{str(entry['end_marker']).strip()}` "
                f"back around kiln's part, then run `{force_command(relative)}`"
            )
        return [
            Finding(
                f"{CODE}.missing",
                Severity.ERROR,
                f"managed block {begin!r} is missing — {advice}",
                path=relative,
            )
        ]
    actual = digest(body)
    if actual != entry["content_hash"]:
        return [
            _error(
                f"managed block {begin!r} has drifted "
                f"({actual} != {entry['content_hash']}) — {_overwrite(relative)}",
                relative,
            )
        ]
    return []


def _read(path: Path) -> str:
    # newline="" keeps CRLF bytes as they are, which is how the engine hashes.
    with path.open(encoding="utf-8", newline="") as handle:
        return handle.read()


def check(config: KilnConfig, root: Path) -> list[Finding]:
    """Compare every recorded artifact against the tree."""
    del config  # the baseline is state.json's business, not config's
    state_path = root / STATE_PATH
    label = STATE_PATH.as_posix()

    if not state_path.exists():
        return [
            Finding(
                "state.missing",
                Severity.ERROR,
                "not found — this is not a kiln repo",
                path=label,
            )
        ]

    state = DocumentUtils.read(state_path)
    declared = state.get("schema_version")
    if declared != umbrella.STATE_SCHEMA_VERSION:
        return [
            Finding(
                "state.schema-version",
                Severity.ERROR,
                f"schema_version is {declared!r}, and this kiln understands "
                f"{umbrella.STATE_SCHEMA_VERSION} — upgrade kiln and re-run `kiln apply`",
                path=label,
            )
        ]

    findings: list[Finding] = []
    for key, entry in sorted(state.get("entries", {}).items()):
        kind = entry.get("kind")
        if kind == "seeded":
            continue
        if kind not in {"managed", "block"}:
            findings.append(
                Finding(
                    "state.unknown-kind",
                    Severity.ERROR,
                    f"entry {key!r} has unknown kind {kind!r}",
                    path=label,
                )
            )
            continue
        if Path(str(entry["path"])) == STATE_PATH:
            findings.append(
                Finding(
                    "state.self-hash",
                    Severity.ERROR,
                    f"state must not hash itself (entry {key!r})",
                    path=label,
                )
            )
            continue
        if kind == "managed":
            findings.extend(_check_managed(root, entry))
        else:
            findings.extend(_check_block(root, key, entry))
    return findings
