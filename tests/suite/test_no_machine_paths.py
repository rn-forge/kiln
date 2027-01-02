"""No test finds anything outside the repository by path."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tests"

PARENTS = re.compile(r"parents\[(\d+)\]")
OUTSIDE = (
    re.compile(r"parents\[\d+\]\)?\.parent\s*/\s*[\"'](ngkit|pykit)[\"']"),
    re.compile(r"(Path\(|/\s*)[\"']\.\./"),
    re.compile(r"(Path\(|/\s*)[\"']rn-forge/"),
    re.compile(r"[\"']/[^\"']*/rn-forge/"),
)
"""A walk above the root, a sibling checkout by name, a `../` joined into a path, and a
`rn-forge/` directory name."""


def _tests() -> list[Path]:
    return [
        path
        for path in sorted(TESTS.rglob("*.py"))
        if "fixtures" not in path.relative_to(TESTS).parts and path != Path(__file__)
    ]


def _offences(path: Path) -> list[str]:
    reach = len(path.relative_to(ROOT).parts) - 1
    found = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if any(int(n) > reach for n in PARENTS.findall(line)) or any(
            pattern.search(line) for pattern in OUTSIDE
        ):
            found.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    return found


def test_no_test_reaches_outside_the_repository() -> None:
    offences = [line for path in _tests() for line in _offences(path)]
    assert offences == []
