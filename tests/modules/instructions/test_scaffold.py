"""The scaffolded body of `README.md`."""

from __future__ import annotations

import subprocess
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest
from tests.conftest import write_config

from rn_forge.kiln.modules.instructions.scaffold import scaffold
from rn_forge.kiln.constants import ArchetypeName
from rn_forge.kiln.composition.manager import load as load_config

ARCHETYPES = (
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_LIB,
)

README = """# demo

What this repository is, in a paragraph.

## Working here

- Run everything through `task`. `task validate` is the gate.
- A file whose first line says it was generated is owned by kiln: edit
  `.rn-forge/kiln/config.toml` and run `task kiln:apply`, never the file. The
  standard is [.rn-forge/kiln/standard.md](.rn-forge/kiln/standard.md).

## Conventions

- Python 3.14, `src/` layout, pyright strict, ruff for lint and format.
"""

BULLETS = (
    "- Run everything through `task`. `task validate` is the gate.\n",
    "- A file whose first line says it was generated is owned by kiln: edit\n"
    "  `.rn-forge/kiln/config.toml` and run `task kiln:apply`, never the file. The\n"
    "  standard is [.rn-forge/kiln/standard.md](.rn-forge/kiln/standard.md).\n",
)


def _root(tmp_path: Path) -> Path:
    return write_config(tmp_path, ArchetypeName.PYTHON_APP, name="demo")


def test_scaffold_writes_only_the_readme(tmp_path: Path) -> None:
    root = _root(tmp_path)
    scaffold(root, load_config(root))
    assert (root / "README.md").read_text(encoding="utf-8") == README
    assert not (root / "AGENTS.md").exists()
    assert not (root / "CLAUDE.md").exists()


def test_scaffold_never_overwrites_a_present_body(tmp_path: Path) -> None:
    root = _root(tmp_path)
    for name in ("README.md", "CLAUDE.md", "AGENTS.md"):
        (root / name).write_text("mine\n", encoding="utf-8")
    scaffold(root, load_config(root))
    for name in ("README.md", "CLAUDE.md", "AGENTS.md"):
        assert (root / name).read_text(encoding="utf-8") == "mine\n"


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_readme_bullets_appear_verbatim_in_every_rendered_readme(
    archetype: str, rendered: Callable[[str], Path]
) -> None:
    text = (rendered(archetype) / "README.md").read_text(encoding="utf-8")
    for bullet in BULLETS:
        assert bullet in README
        assert bullet in text


def test_readme_is_mdformat_clean(
    tmp_path: Path, rendered: Callable[[str], Path]
) -> None:
    """Formatted under the `.mdformat.toml` a rendered repo carries."""
    root = _root(tmp_path)
    scaffold(root, load_config(root))
    (root / ".mdformat.toml").write_bytes(
        (rendered(ArchetypeName.PYTHON_APP) / ".mdformat.toml").read_bytes()
    )
    result = subprocess.run(
        [sys.executable, "-m", "mdformat", "--check", "README.md"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


WEB_CONFIG = """schema_version = 1

[repository]
name = "{name}"
owner = "rn-forge"
archetype = "python-web-api"

[archetype."python-web-api"]
backend = "fastapi"
{extra}
"""


def _mdformat_check(
    root: Path, rendered: Callable[[str], Path]
) -> subprocess.CompletedProcess[str]:
    (root / ".mdformat.toml").write_bytes(
        (rendered(ArchetypeName.PYTHON_APP) / ".mdformat.toml").read_bytes()
    )
    return subprocess.run(
        [sys.executable, "-m", "mdformat", "--check", "README.md"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("name", "extra", "app_path"),
    [
        ("demo", "", "apps/api/src/demo_api/app.py"),
        (
            "a-rather-long-repository-name",
            'api_dir = "services/backend-api"',
            "services/backend-api/src/a_rather_long_repository_name_api/app.py",
        ),
    ],
)
def test_web_readme_names_the_api_path_and_is_mdformat_clean(
    tmp_path: Path,
    name: str,
    extra: str,
    app_path: str,
    rendered: Callable[[str], Path],
) -> None:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(WEB_CONFIG.format(name=name, extra=extra), encoding="utf-8")
    scaffold(tmp_path, load_config(tmp_path))

    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert f"`{app_path}`" in readme
    assert "`task api:dev`" in readme
    assert "`app`" in readme
    assert "repo-owned" in readme
    result = _mdformat_check(tmp_path, rendered)
    assert result.returncode == 0, result.stdout + result.stderr


FASTAPI_MODULE = """The smallest such module uses `rn-forge-fastapi`'s standard application:

```python
from rn_forge.fastapi import AppConfig, FastApiApp

app = FastApiApp(AppConfig())
```
"""


def test_fastapi_readme_shows_the_standard_module(
    tmp_path: Path, rendered: Callable[[str], Path]
) -> None:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(WEB_CONFIG.format(name="demo", extra=""), encoding="utf-8")
    scaffold(tmp_path, load_config(tmp_path))

    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert FASTAPI_MODULE in readme
    before, after = readme.split(FASTAPI_MODULE)
    assert before.endswith("are repo-owned from then on.\n\n")
    assert "create that module yourself" not in readme
    assert "seeded it with a small router and a test" in readme.replace("\n", " ")
    assert after.startswith("\n## Conventions")
    result = _mdformat_check(tmp_path, rendered)
    assert result.returncode == 0, result.stdout + result.stderr


def test_django_readme_has_no_fastapi_module(
    tmp_path: Path, rendered: Callable[[str], Path]
) -> None:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(
        WEB_CONFIG.format(name="demo", extra="").replace(
            'backend = "fastapi"', 'backend = "django"'
        ),
        encoding="utf-8",
    )
    scaffold(tmp_path, load_config(tmp_path))

    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "## Running the API" in readme
    assert "rn_forge.fastapi" not in readme
    result = _mdformat_check(tmp_path, rendered)
    assert result.returncode == 0, result.stdout + result.stderr


def test_non_web_readme_has_no_api_section(tmp_path: Path) -> None:
    root = _root(tmp_path)
    scaffold(root, load_config(root))
    assert "api:dev" not in (root / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_readme_carries_no_agent_directive(
    archetype: str, rendered: Callable[[str], Path]
) -> None:
    text = (rendered(archetype) / "README.md").read_text(encoding="utf-8")
    assert "CLAUDE.md" not in text
    assert "AGENTS.md" not in text
    assert "agent" not in text.lower()


STANDARD_ARCHETYPES = (
    ArchetypeName.PYTHON_APP,
    ArchetypeName.PYTHON_TOOL,
    ArchetypeName.PYTHON_LIB,
    ArchetypeName.PYTHON_WEB_API,
    ArchetypeName.PYTHON_WEB_APP,
    ArchetypeName.NODE_LIB,
)


FLAGS = {
    ArchetypeName.PYTHON_WEB_API: {"backend": "fastapi", "allow_untested": True},
    ArchetypeName.PYTHON_WEB_APP: {"backend": "fastapi", "frontend": "angular"},
}


def _cell(
    archetype: str, profile: str, tmp_path: Path, rendered: Callable[[str], Path]
) -> Path:
    if profile == "mkdocs":
        return rendered(archetype)
    from rn_forge.kiln.commands.new import new

    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(tmp_path)
        new(
            Path(archetype),
            archetype=archetype,
            owner="rn-forge",
            yes=True,
            **FLAGS.get(archetype, {}),
        )
    return tmp_path / archetype


@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_standard_says_kiln_writes_no_instruction_body(
    archetype: str, rendered: Callable[[str], Path]
) -> None:
    path = rendered(archetype) / ".rn-forge" / "kiln" / "standard.md"
    text = " ".join(path.read_text(encoding="utf-8").split())
    assert (
        "`AGENTS.md` and `CLAUDE.md` are owner files, and kiln writes neither body"
        in text
    )
    assert "the bodies of `AGENTS.md`" not in text
    assert "`CLAUDE.md` is `@AGENTS.md`" not in text


@pytest.mark.parametrize("profile", ["mkdocs", "none"])
@pytest.mark.parametrize("archetype", STANDARD_ARCHETYPES)
def test_standard_is_mdformat_clean(
    archetype: str,
    profile: str,
    tmp_path: Path,
    rendered: Callable[[str], Path],
) -> None:
    cell = _cell(archetype, profile, tmp_path, rendered)
    root = tmp_path / "check"
    (root / ".rn-forge" / "kiln").mkdir(parents=True)
    (root / ".mdformat.toml").write_bytes((cell / ".mdformat.toml").read_bytes())
    (root / ".rn-forge" / "kiln" / "standard.md").write_bytes(
        (cell / ".rn-forge" / "kiln" / "standard.md").read_bytes()
    )
    result = subprocess.run(
        [sys.executable, "-m", "mdformat", "--check", ".rn-forge/kiln/standard.md"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_seeded_mdformat_config_has_no_exclude(
    rendered: Callable[[str], Path],
) -> None:
    text = (rendered(ArchetypeName.PYTHON_TOOL) / ".mdformat.toml").read_text(
        encoding="utf-8"
    )
    assert "standard.md" not in text
    assert set(tomllib.loads(text)) == {"wrap", "plugin"}
