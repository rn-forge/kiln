"""The module contract and its registry."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from rn_forge.commons.exceptions import AppException

from rn_forge.kiln.composition import registry
from rn_forge.kiln.modules.base import KilnModule, ModuleRegistry, Option
from rn_forge.kiln.composition.registry import builtin

PYRIGHT = Path(sys.executable).parent / "pyright"

STUB = """
from collections.abc import Mapping, Sequence
from pathlib import Path

from rn_forge.commons.findings import Finding
from rn_forge.commons.generation import Artifact

from rn_forge.kiln.config import KilnConfig
from rn_forge.kiln.modules.base import ModuleRegistry, Option


class Stub:
    name = "stub"
    def options(self) -> Sequence[Option]:
        return ()
{artifacts}
    def tool_dependencies(self, config: KilnConfig) -> Mapping[str, Sequence[str]]:
        return {{}}
    def checks(self, config: KilnConfig, root: Path) -> Sequence[Finding]:
        return ()


ModuleRegistry([Stub()])
"""

ARTIFACTS = """
    def artifacts(self, config: KilnConfig, root: Path) -> Sequence[Artifact]:
        return ()
"""


class Stub:
    def __init__(self, name: str, *flags: str) -> None:
        self.name = name
        self._flags = flags

    def options(self) -> Sequence[Option]:
        return tuple(Option(flag, f"{self.name}.{flag}", "") for flag in self._flags)

    def artifacts(self, config, root):
        return ()

    def tool_dependencies(self, config):
        return {}

    def checks(self, config, root):
        return ()


def _pyright(tmp_path: Path, source: str) -> subprocess.CompletedProcess[str]:
    path = tmp_path / "stub_module.py"
    path.write_text(source, encoding="utf-8")
    return subprocess.run(
        [str(PYRIGHT), "--pythonpath", sys.executable, str(path)],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
    )


def test_a_stub_module_that_implements_the_contract_registers() -> None:
    registry = ModuleRegistry([Stub("stub", "flag")])
    assert [module.name for module in registry.modules] == ["stub"]


def test_a_complete_stub_typechecks(tmp_path: Path) -> None:
    result = _pyright(tmp_path, STUB.format(artifacts=ARTIFACTS))
    assert result.returncode == 0, result.stdout


def test_a_stub_missing_a_member_fails_typecheck(tmp_path: Path) -> None:
    result = _pyright(tmp_path, STUB.format(artifacts=""))
    assert result.returncode != 0
    assert '"artifacts" is not present' in result.stdout


def test_two_modules_declaring_one_option_fail_naming_both_and_the_option() -> None:
    with pytest.raises(AppException) as caught:
        ModuleRegistry([Stub("left", "shared"), Stub("right", "own", "shared")])
    message = caught.value.message
    assert "'left'" in message and "'right'" in message and "--shared" in message


def test_the_module_contract_declares_no_config_section() -> None:
    assert "section" not in KilnModule.__dict__
    assert "config_model" not in KilnModule.__dict__
    assert not any(hasattr(module, "section") for module in builtin().modules)


def test_every_shipped_module_registers_without_a_collision() -> None:
    assert [module.name for module in builtin().modules] == [
        "core",
        "python",
        "node",
        "docs",
        "tasks",
        "cicd",
        "instructions",
    ]


def test_builtin_is_cached() -> None:
    assert registry.builtin() is registry.builtin()


def test_no_module_declares_checks() -> None:
    modules = Path(registry.__file__).parent
    offenders = [
        str(path)
        for path in modules.rglob("*.py")
        if "def checks(self" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
