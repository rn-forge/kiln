"""What a feature page's `## Acceptance` section holds."""

from __future__ import annotations

import re
from pathlib import Path

from tests.modules.docs.test_artifacts import _codes, _new, _root, _structures

from rn_forge.kiln.composition import cycle
from rn_forge.kiln.composition.manager import load as load_config
from rn_forge.kiln.modules.docs import DOCS, generate

REPOSITORY = Path(__file__).resolve().parents[3]

_SCRIPTED_FEATURE = """\
# F1.1 — Read a file

|  |  |
| -- | -- |
| **State** | Closed |
| **Parent** | [E1](index.md) |
| **Iteration** | [Release 1](../../../../releases/R1-R10/release-1/index.md) |
| **Start Date** | 2026-01-01 |
| **Closed Date** | 2026-02-01 |
| **Predecessors** | — |

<!-- BEGIN derived stories -->
<!-- END derived stories -->

## S1.1.1 — Read one

**State:** Closed (2026-02-01)

**Acceptance:**

- The file is read.

## Acceptance

```bash
set -euo pipefail
task test -- tests/test_read.py   # S1.1.1
```
"""

_EPIC = """\
# E1 — Import

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-01-01 |
| **Closed Date** | 2026-02-01 |

<!-- BEGIN derived features -->
<!-- END derived features -->
"""

_RELEASE = """\
# Release 1 — First

|  |  |
| -- | -- |
| **Status** | planned |

## Scope

<!-- BEGIN derived scope -->
<!-- END derived scope -->
"""


def test_the_spec_rules_ask_for_tests_not_a_script(tmp_path: Path) -> None:
    rules = _structures(_root(tmp_path))["docs/specs/_structure.md"]
    assert "task validate" in rules
    assert "## Acceptance" in rules
    flat = " ".join(rules.split())
    sentences = re.split(r"(?<=\.) ", flat)
    old = [s for s in sentences if "closed under the old rule" in s]
    assert len(old) == 1
    rest = flat.replace(old[0], "")
    for gone in ("absent()", "fails_with", "set -euo pipefail", "acceptance block"):
        assert gone not in rest


def test_the_board_states_the_same_rule(tmp_path: Path) -> None:
    root = _root(tmp_path)
    artifacts = {a.key: a.content for a in DOCS.artifacts(load_config(root), root)}
    board = " ".join(artifacts["docs/specs/index.md"].split())
    assert "lists only what a person has to check" in board
    assert "fails loudly" not in board


def test_a_feature_page_with_a_script_passes_the_checks(tmp_path: Path) -> None:
    root = _new(tmp_path)
    epic = root / "docs/specs/epics/E1-E10/E1-import"
    epic.mkdir(parents=True)
    (epic / "index.md").write_text(_EPIC, encoding="utf-8")
    (epic / "F1.1-read-a-file.md").write_text(_SCRIPTED_FEATURE, encoding="utf-8")
    release = root / "docs/releases/R1-R10/release-1/index.md"
    release.parent.mkdir(parents=True, exist_ok=True)
    release.write_text(_RELEASE, encoding="utf-8")
    index = root / "docs/releases/index.md"
    text = index.read_text(encoding="utf-8")
    index.write_text(
        f"{text}\n- [First](R1-R10/release-1/index.md)\n", encoding="utf-8"
    )
    cycle.apply(root)
    generate.generate(root)

    assert _codes(root) == []


def test_no_open_feature_ends_with_a_script() -> None:
    scripted = []
    for page in sorted(REPOSITORY.glob("docs/specs/epics/**/F*.md")):
        text = page.read_text(encoding="utf-8")
        if not re.search(r"^\| \*\*State\*\* +\| (New|Active) ", text, flags=re.M):
            continue
        section = re.search(r"(?ms)^## Acceptance$(.*?)(?=^## |\Z)", text)
        if section and re.search(r"^ *(```|~~~)", section[1], flags=re.M):
            scripted.append(page.name)
    assert scripted == []
