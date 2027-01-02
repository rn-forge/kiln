"""`kiln apply` renders ruff's TID251 ban table into each `pyproject.toml`."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.collections import DictUtils

from rn_forge.kiln.constants import ArchetypeName, CONFIG_PATH, UMBRELLA
from rn_forge.kiln.commands.apply import apply
from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.python import bans, replacements
from rn_forge.kiln.modules.python.replacements import Replacement
from rn_forge.kiln.composition.manager import load as load_config

RMTREE = Replacement(
    "shutil.rmtree",
    "rn_forge.commons.fs.paths.PathUtils.delete",
    "0.11.0",
    None,
    "rn-forge-commons",
)
MESSAGE = "use rn_forge.commons.fs.paths.PathUtils.delete (rn-forge-commons >= 0.11.0)"
FLOOR = re.compile(r"rn-forge-commons>=[0-9.]+")


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, rendered_copy: Callable[..., Path]) -> Path:
    """A writable copy of the rendered `python-tool` repo, as the working directory."""
    root = rendered_copy(ArchetypeName.PYTHON_TOOL)
    monkeypatch.chdir(root)
    return root


def _map(monkeypatch: pytest.MonkeyPatch, *entries: Replacement) -> None:
    monkeypatch.setattr(replacements, "load_map", lambda: tuple(entries))


def _floor(path: Path, version: str) -> None:
    text = path.read_text(encoding="utf-8")
    path.write_text(FLOOR.sub(f"rn-forge-commons>={version}", text), encoding="utf-8")


def _lint(path: Path) -> dict[str, object]:
    return DictUtils.get_mapping(DocumentUtils.read(path), "tool.ruff.lint")


def _bans(path: Path) -> dict[str, object]:
    return DictUtils.get_mapping(_lint(path), "flake8-tidy-imports.banned-api")


def _ignores(path: Path) -> dict[str, object]:
    return DictUtils.get_mapping(_lint(path), "per-file-ignores")


def test_a_ban_is_rendered_with_its_message(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    _floor(repo / "pyproject.toml", "0.11.0")
    apply()
    lint = _lint(repo / "pyproject.toml")
    assert "TID251" in lint["extend-select"]
    assert DictUtils.as_mapping(_bans(repo / "pyproject.toml")["shutil.rmtree"]) == {
        "msg": MESSAGE
    }


def test_a_ban_above_the_declared_floor_is_not_rendered(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    _floor(repo / "pyproject.toml", "0.10.0")
    apply()
    lint = _lint(repo / "pyproject.toml")
    assert _bans(repo / "pyproject.toml") == {}
    assert "TID251" not in lint.get("extend-select", [])


def test_other_extend_select_codes_are_kept(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    pyproject = repo / "pyproject.toml"
    _floor(pyproject, "0.11.0")
    text = pyproject.read_text(encoding="utf-8")
    header = "[tool.ruff.lint]\n"
    if header not in text:
        text = text.replace(
            "[tool.ruff.lint.per-file-ignores]",
            f"{header}\n[tool.ruff.lint.per-file-ignores]",
            1,
        )
    text = re.sub(r"(?m)^extend-select = .*\n", "", text)
    pyproject.write_text(
        text.replace(header, f'{header}extend-select = ["I"]\n', 1),
        encoding="utf-8",
    )
    apply()
    assert _lint(pyproject)["extend-select"] == ["I", "TID251"]


def test_a_ban_that_leaves_the_map_is_removed(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pyproject = repo / "pyproject.toml"
    _floor(pyproject, "0.11.0")
    _map(monkeypatch, RMTREE)
    apply()
    assert _bans(pyproject)
    _map(monkeypatch)
    apply()
    lint = _lint(pyproject)
    assert "flake8-tidy-imports" not in lint
    assert "extend-select" not in lint


def test_a_second_apply_changes_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    pyproject = repo / "pyproject.toml"
    _floor(pyproject, "0.11.0")
    apply()
    first = pyproject.read_bytes()
    apply()
    assert pyproject.read_bytes() == first


def test_a_dry_run_writes_no_bans(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _map(monkeypatch, RMTREE)
    pyproject = repo / "pyproject.toml"
    _floor(pyproject, "0.11.0")
    before = pyproject.read_bytes()
    apply(dry_run=True)
    assert pyproject.read_bytes() == before


def test_the_test_glob_ignores_tid251(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pyproject = repo / "pyproject.toml"
    for entries in ((), (RMTREE,)):
        _map(monkeypatch, *entries)
        _floor(pyproject, "0.11.0")
        apply()
        assert _ignores(pyproject)["tests/*"] == [
            "ANN",
            "D",
            "PLR2004",
            "S101",
            "TID251",
        ]


def _workspace(root: Path, members: dict[str, str]) -> KilnConfig:
    """Point the rendered `python-lib` at *members*, a path to its project name."""
    config = root / CONFIG_PATH
    paths = ", ".join(f'"{path}"' for path in members)
    config.write_text(
        re.sub(
            r"packages = \[[^\]]*\]",
            f"packages = [{paths}]",
            config.read_text(encoding="utf-8"),
        ),
        encoding="utf-8",
    )
    for path, name in members.items():
        (root / path).mkdir(parents=True, exist_ok=True)
        (root / path / "pyproject.toml").write_text(
            f'[project]\nname = "{name}"\nversion = "0.1.0"\n'
            'dependencies = ["rn-forge-commons>=0.11.0"]\n',
            encoding="utf-8",
        )
    return load_config(root)


@pytest.fixture
def lib(monkeypatch: pytest.MonkeyPatch, rendered_copy: Callable[..., Path]) -> Path:
    root = rendered_copy(ArchetypeName.PYTHON_LIB)
    monkeypatch.chdir(root)
    return root


def test_a_workspace_root_uses_its_members_floors(
    lib: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    config = _workspace(lib, {"packages/alpha": "alpha"})
    assert Path("pyproject.toml") in bans.reconcile(lib, config)
    root = lib / "pyproject.toml"
    assert "shutil.rmtree" in _bans(root)
    assert "TID251" in _lint(root)["extend-select"]
    assert _ignores(root)["**/tests/*"] == ["ANN", "D", "PLR2004", "S101", "TID251"]


def test_a_library_member_has_no_ruff_table(
    lib: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    config = _workspace(lib, {"packages/alpha": "alpha"})
    bans.reconcile(lib, config)
    document = DocumentUtils.read(lib / "packages/alpha/pyproject.toml")
    assert "ruff" not in DictUtils.get_mapping(document, "tool")


def test_a_provider_member_is_exempt_in_its_source_directory(
    lib: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    config = _workspace(
        lib,
        {"packages/rn-forge-commons": "rn-forge-commons", "packages/other": "other"},
    )
    bans.reconcile(lib, config)
    ignores = _ignores(lib / "pyproject.toml")
    assert ignores["packages/rn-forge-commons/src/**"] == ["TID251"]
    assert "packages/other/src/**" not in ignores


def test_each_provider_distribution_is_exempt(
    lib: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch)
    config = _workspace(
        lib,
        {"packages/cli": "rn_forge-cli", "packages/tooling": "rn-forge-tooling"},
    )
    bans.reconcile(lib, config)
    ignores = _ignores(lib / "pyproject.toml")
    assert ignores["packages/cli/src/**"] == ["TID251"]
    assert ignores["packages/tooling/src/**"] == ["TID251"]


def test_a_stale_tid251_only_key_is_removed(
    lib: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch)
    config = _workspace(lib, {"packages/rn-forge-commons": "rn-forge-commons"})
    bans.reconcile(lib, config)
    config = _workspace(lib, {"packages/other": "other"})
    bans.reconcile(lib, config)
    assert "packages/rn-forge-commons/src/**" not in _ignores(lib / "pyproject.toml")


RAW = "src/python_tool/adapters/process.py"


def _raw_imports(root: Path, *globs: str) -> None:
    DocumentUtils.update(
        root / CONFIG_PATH,
        {"archetype": {ArchetypeName.PYTHON_TOOL: {"raw_imports": list(globs)}}},
    )


def test_raw_imports_become_per_file_ignores(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    _raw_imports(repo, RAW)
    apply()
    assert _ignores(repo / "pyproject.toml")[RAW] == ["TID251"]


def test_a_dropped_raw_import_is_removed(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _map(monkeypatch, RMTREE)
    pyproject = repo / "pyproject.toml"
    DocumentUtils.update(
        pyproject,
        {"tool": {"ruff": {"lint": {"per-file-ignores": {"scripts/*": ["T201"]}}}}},
    )
    _raw_imports(repo, RAW)
    apply()
    _raw_imports(repo)
    apply()
    ignores = _ignores(pyproject)
    assert RAW not in ignores
    assert ignores["scripts/*"] == ["T201"]
    assert "TID251" in ignores["tests/*"]


@pytest.mark.network
@pytest.mark.slow
def test_scripts_are_exempt_from_the_banned_modules(
    monkeypatch: pytest.MonkeyPatch, rendered_copy: Callable[..., Path]
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_WEB_APP)
    monkeypatch.chdir(root)
    _map(monkeypatch, RMTREE)
    config = load_config(root)
    pyproject = root / "pyproject.toml"
    DocumentUtils.update(
        pyproject,
        {"tool": {"ruff": {"lint": {"per-file-ignores": {"scripts/**": ["T201"]}}}}},
    )

    bans.reconcile(root, config)

    assert _ignores(pyproject)["scripts/**"] == ["T201", "TID251"]
    member = root / config.settings.api_dir / "pyproject.toml"
    document = DocumentUtils.read(member)
    ignores = DictUtils.get_mapping(document, "tool").get("ruff", {})
    assert "scripts/**" not in ignores.get("lint", {}).get("per-file-ignores", {})
    assert bans.reconcile(root, config) == []


def test_kiln_renders_its_own_bans(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[3]
    committed = DocumentUtils.read(source / "pyproject.toml")
    (tmp_path / UMBRELLA.as_posix()).mkdir(parents=True)
    shutil.copy(source / CONFIG_PATH, tmp_path / CONFIG_PATH)
    document = DocumentUtils.read_document(source / "pyproject.toml")
    lint = document["tool"]["ruff"]["lint"]
    del lint["extend-select"]
    del lint["flake8-tidy-imports"]
    ignores = lint["per-file-ignores"]
    for glob in list(ignores):
        if list(ignores[glob]) == ["TID251"]:
            del ignores[glob]
    DocumentUtils.write_document(tmp_path / "pyproject.toml", document)

    config = load_config(tmp_path)
    assert bans.reconcile(tmp_path, config)

    rendered = DocumentUtils.read(tmp_path / "pyproject.toml")
    assert rendered["tool"]["ruff"] == committed["tool"]["ruff"]


def test_kiln_bans_every_document_parser() -> None:
    source = Path(__file__).resolve().parents[3]
    banned = set(_bans(source / "pyproject.toml"))
    for name in ("yaml", "ruamel", "tomlkit", "markdown", "markdown_it"):
        assert name in banned, name
