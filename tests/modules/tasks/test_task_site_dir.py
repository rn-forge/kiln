"""`[docs] site_dir` is honoured everywhere."""

from __future__ import annotations
import pytest
from pathlib import Path
from rn_forge.kiln.composition import cycle
from tests.modules.tasks.support import _load, _root
from rn_forge.kiln.constants import ArchetypeName, BACKUPS, CONFIG_PATH, RENDERED
from rn_forge.kiln.composition.manager import load as load_config


WEB_ROOTS = """
schema_version = 1

[repository]
name = "demo"
owner = "rn-forge"
archetype = "python-web-app"

[docs]
{site_dir}
[archetype."python-web-app"]
backend = "fastapi"
frontend = "angular"
"""


SKIPPED_ROOTS = (
    CONFIG_PATH.as_posix(),
    BACKUPS.as_posix(),
    RENDERED.as_posix(),
    ".git",
)


def _site_dir_root(tmp_path: Path, archetype: str, site_dir: str) -> Path:
    line = f'site_dir = "{site_dir}"\n'
    if archetype == ArchetypeName.PYTHON_WEB_APP:
        config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
        config.parent.mkdir(parents=True)
        config.write_text(WEB_ROOTS.format(site_dir=line), encoding="utf-8")
        return tmp_path
    root = _root(tmp_path, archetype, extra=line)
    return root


@pytest.mark.parametrize(
    "archetype",
    [
        ArchetypeName.PYTHON_TOOL,
        ArchetypeName.PYTHON_LIB,
        ArchetypeName.NODE_LIB,
        ArchetypeName.PYTHON_WEB_APP,
    ],
)
def test_no_default_literal_with_a_custom_site_dir(
    tmp_path: Path, archetype: str
) -> None:
    root = _site_dir_root(tmp_path, archetype, "out/site")
    cycle.apply(root)
    leaks = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if not path.is_file() or any(
            rel == skip or rel.startswith(skip + "/") for skip in SKIPPED_ROOTS
        ):
            continue
        if b".docs-site" in path.read_bytes():
            leaks.append(rel)
    assert leaks == []

    assert "out/site/" in _load(root, "tasks/docs.yml")["tasks"]["build"]["desc"]
    if archetype == ArchetypeName.NODE_LIB:
        site = _load(root, "tasks/ci.yml")["tasks"]["docs:site"]
        assert "{{.DEVOPS}} site-assemble out/site" in site["cmds"]
        assert "out/site" in site["desc"]
        text = (root / ".github/workflows/_docs.yml").read_text(encoding="utf-8")
        assert "path: out/site\n" in text


def test_empty_site_dir_means_mkdocs_default(tmp_path: Path) -> None:
    root = _site_dir_root(tmp_path, ArchetypeName.NODE_LIB, "")
    cycle.apply(root)
    assert (
        "{{.DEVOPS}} site-assemble site"
        in _load(root, "tasks/ci.yml")["tasks"]["docs:site"]["cmds"]
    )
    assert "path: site\n" in (root / ".github/workflows/_docs.yml").read_text(
        encoding="utf-8"
    )
    assert "site/" in _load(root, "tasks/docs.yml")["tasks"]["build"]["desc"]
    assert ".docs-site" not in _load(root, "tasks/docs.yml")["tasks"]["build"]["desc"]
    assert "site_dir" not in (root / "mkdocs.yml").read_text(encoding="utf-8")


def test_clean_removes_the_scratch_root(tmp_path: Path) -> None:
    root = _root(tmp_path / "default")
    cycle.apply(root)
    cmds = _load(root, "tasks/workspace.yml")["tasks"]["clean"]["cmds"]
    assert any(c.startswith("rm -rf ") and ".tmp" in c.split() for c in cmds)
    docs = _load(root, "tasks/docs.yml")["tasks"]["clean"]["cmds"]
    site_dir = load_config(root).docs_site_dir
    assert any(c.startswith("rm -rf ") and site_dir in c.split() for c in docs)

    custom = _root(
        tmp_path / "custom",
        extra='\n[tasks]\n[tasks.command_overrides]\n"workspace:clean" = "echo hi"\n',
    )
    cycle.apply(custom)
    cmds = _load(custom, "tasks/workspace.yml")["tasks"]["clean"]["cmds"]
    assert cmds == ["echo hi"]
