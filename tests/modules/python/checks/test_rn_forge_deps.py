"""The dependency contract fails when it should.

A lint that has never rejected anything is a lint nobody has tested. Ported
from `tests/test_rn_forge_deps.py`, which ran the golden repo's committed
`check_rn_forge_deps.py` as a subprocess; the rules and their fixtures are the
same, and the check is now called directly (kiln ADR-0006).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from tests.conftest import MISSING_REQUIRED, run_check, write_config

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Severity

from rn_forge.kiln.constants import ArchetypeName, PYKIT_GIT
from rn_forge.kiln import archetypes, checks
from rn_forge.kiln.commands.doctor import doctor
from rn_forge.kiln.modules.python import bans, replacements
from rn_forge.kiln.modules.python.checks import rn_forge_deps
from rn_forge.kiln.modules.python.replacements import Replacement
from rn_forge.kiln.composition.manager import load as load_config


def pinned(distribution: str) -> str:
    tag = f"{distribution}-v{archetypes.RN_FORGE_SEEDS[distribution]}"
    return f"{distribution} @ {PYKIT_GIT}@{tag}#subdirectory=packages/{distribution}"


# The python-tool archetype's whole required set — the fixtures below are
# checked as that archetype, so one missing any of the three would be testing
# the `required` rule rather than the one it means to.
REQUIRED_URLS = [
    pinned("rn-forge-commons"),
    pinned("rn-forge-cli"),
    pinned("rn-forge-tooling"),
]
PINNED_URL = REQUIRED_URLS[0]
UNPINNED_URL = (
    "rn-forge-commons @ git+https://github.com/rn-forge/pykit"
    "#subdirectory=packages/rn-forge-commons"
)
REQUIRED_BLOCK = ", ".join(f'"{url}"' for url in REQUIRED_URLS)

COMPLIANT = f"""
[project]
name = "example"
version = "0.1.0"
dependencies = [{REQUIRED_BLOCK}]
"""

FORBIDDEN_KIT = f"""
[project]
name = "example"
version = "0.1.0"
dependencies = [{REQUIRED_BLOCK}]

[dependency-groups]
dev = ["rn-forge-agentkit>=0.6.0"]
"""

UNPINNED = f"""
[project]
name = "example"
version = "0.1.0"
dependencies = ["{UNPINNED_URL}", "{REQUIRED_URLS[1]}", "{REQUIRED_URLS[2]}"]
"""

# The exact shape ADR-0005 rejects: resolvable in the workspace, unresolvable
# for anyone who installs the built wheel.
SOURCE_OVERRIDE_ONLY = f"""
[project]
name = "example"
version = "0.1.0"
dependencies = ["rn-forge-commons", "{REQUIRED_URLS[1]}", "{REQUIRED_URLS[2]}"]

[tool.uv.sources]
rn-forge-commons = {{ git = "https://github.com/rn-forge/pykit", subdirectory = "packages/rn-forge-commons", tag = "rn-forge-commons-v0.2.2" }}
"""

EXTRA_ON_ALLOWED = f"""
[project]
name = "example"
version = "0.1.0"
dependencies = [
  "rn-forge-commons[excel] @ {PINNED_URL.partition(" @ ")[2]}",
  "{REQUIRED_URLS[1]}",
  "{REQUIRED_URLS[2]}",
]
"""

# How a repo used to take kiln: a dev dependency, from a path source.
KILN_FROM_PATH = f"""
[project]
name = "example"
version = "0.1.0"
dependencies = [{REQUIRED_BLOCK}]

[dependency-groups]
dev = ["rn-forge-kiln"]

[tool.uv.sources]
rn-forge-kiln = {{ path = "../kiln", editable = true }}
"""


def run(root: Path) -> list[str]:
    return [str(f) for f in run_check(rn_forge_deps.NAME, root)]


WEB_REQUIRED_URLS = [
    pinned("rn-forge-commons"),
    pinned("rn-forge-cli"),
    pinned("rn-forge-web"),
    pinned("rn-forge-fastapi"),
]
WEB_REQUIRED_BLOCK = ", ".join(f'"{url}"' for url in WEB_REQUIRED_URLS)

WEB_COMPLIANT = f"""
[project]
name = "demo-api"
version = "0.1.0"
dependencies = [{WEB_REQUIRED_BLOCK}]
"""

WEB_MISSING_WEB = f"""
[project]
name = "demo-api"
version = "0.1.0"
dependencies = ["{WEB_REQUIRED_URLS[0]}", "{WEB_REQUIRED_URLS[1]}", "{WEB_REQUIRED_URLS[3]}"]
"""

WEB_OTHER_FRAMEWORK = f"""
[project]
name = "demo-api"
version = "0.1.0"
dependencies = [{WEB_REQUIRED_BLOCK}, "{pinned("rn-forge-django")}"]
"""

WEB_CODEGEN_RUNTIME = f"""
[project]
name = "demo-api"
version = "0.1.0"
dependencies = [
  "{WEB_REQUIRED_URLS[0]}",
  "{WEB_REQUIRED_URLS[1]}",
  "{WEB_REQUIRED_URLS[2]}",
  "rn-forge-fastapi[codegen] @ {WEB_REQUIRED_URLS[3].partition(" @ ")[2]}",
]
"""

WEB_CODEGEN_DEV_GROUP = f"""
[project]
name = "demo-api"
version = "0.1.0"
dependencies = [{WEB_REQUIRED_BLOCK}]

[dependency-groups]
dev = ["rn-forge-fastapi[codegen] @ {WEB_REQUIRED_URLS[3].partition(" @ ")[2]}"]
"""


def _web_root(tmp_path: Path, pyproject: str) -> Path:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        "schema_version = 1\n\n"
        "[repository]\n"
        'name = "demo"\n'
        'owner = "rn-forge"\n'
        'archetype = "python-web-api"\n\n'
        '[archetype."python-web-api"]\n'
        'backend = "fastapi"\n',
        encoding="utf-8",
    )
    member = tmp_path / "apps" / "api" / "pyproject.toml"
    member.parent.mkdir(parents=True, exist_ok=True)
    member.write_text(pyproject, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        "[tool.uv]\npackage = false\n", encoding="utf-8"
    )
    return tmp_path


def test_a_compliant_web_member_passes(tmp_path: Path) -> None:
    assert run(_web_root(tmp_path, WEB_COMPLIANT)) == []


def test_a_web_root_may_declare_auth(tmp_path: Path) -> None:
    pyproject = WEB_COMPLIANT.rstrip("\n")[:-1] + ', "rn-forge-auth>=0.1.0,<0.2"]\n'
    codes = [
        f.code for f in run_check(rn_forge_deps.NAME, _web_root(tmp_path, pyproject))
    ]
    assert f"{rn_forge_deps.CODE}.not-allowed" not in codes


def test_a_web_root_may_declare_sqlalchemy(tmp_path: Path) -> None:
    pyproject = (
        WEB_COMPLIANT.rstrip("\n")[:-1]
        + ', "rn-forge-sqlalchemy[migrations]>=0.2.4,<0.3"]\n'
    )
    codes = [
        f.code for f in run_check(rn_forge_deps.NAME, _web_root(tmp_path, pyproject))
    ]
    assert f"{rn_forge_deps.CODE}.not-allowed" not in codes


def test_a_member_lacking_rn_forge_web_is_refused(tmp_path: Path) -> None:
    reported = run(_web_root(tmp_path, WEB_MISSING_WEB))
    assert any("rn-forge-web" in line for line in reported)


def test_a_member_naming_the_other_framework_is_refused(
    tmp_path: Path,
) -> None:
    reported = run(_web_root(tmp_path, WEB_OTHER_FRAMEWORK))
    assert any(
        "rn-forge-django" in line and "not in this archetype" in line
        for line in reported
    )


def test_codegen_extra_in_runtime_dependencies_is_refused(
    tmp_path: Path,
) -> None:
    reported = run(_web_root(tmp_path, WEB_CODEGEN_RUNTIME))
    assert any("[codegen]" in line for line in reported)


def test_codegen_extra_in_a_dev_group_is_accepted(tmp_path: Path) -> None:
    assert run(_web_root(tmp_path, WEB_CODEGEN_DEV_GROUP)) == []


def test_a_compliant_repo_passes(repo) -> None:
    assert run(repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": COMPLIANT})) == []


def test_an_extra_on_an_allowed_distribution_is_still_allowed(repo) -> None:
    """`rn-forge-commons[excel]` is the same distribution, not a different one."""
    assert (
        run(repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": EXTRA_ON_ALLOWED}))
        == []
    )


@pytest.mark.parametrize(
    ("pyproject", "expected"),
    [
        (MISSING_REQUIRED, "requires a dependency on `rn-forge-commons`"),
        (FORBIDDEN_KIT, "not in this archetype's allowed set"),
        (UNPINNED, "names no tag or rev"),
        (SOURCE_OVERRIDE_ONLY, "does not survive into a built wheel"),
    ],
    ids=["required", "allowed", "pinned", "source-override"],
)
def test_each_rule_rejects_its_violation(repo, pyproject: str, expected: str) -> None:
    reported = run(repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": pyproject}))
    assert reported, "the rule accepted its own violation"
    assert any(expected in line for line in reported)
    assert all("pyproject.toml" in line for line in reported)


@pytest.mark.parametrize(
    "entry",
    [
        "rn-forge-agentkit>=0.6.0",
        "rn.forge.agentkit>=0.6.0",
        "RN_Forge.AgentKit>=0.6.0",
    ],
    ids=["control", "dotted", "mixed"],
)
def test_a_spelling_of_a_forbidden_kit_is_still_governed(repo, entry: str) -> None:
    pyproject = FORBIDDEN_KIT.replace("rn-forge-agentkit>=0.6.0", entry)
    reported = run(repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": pyproject}))
    assert any(
        "not in this archetype's allowed set" in line and "rn-forge-agentkit" in line
        for line in reported
    )


def test_an_allowed_kit_spelled_with_dots_is_allowed(repo) -> None:
    pyproject = COMPLIANT.replace("rn-forge-commons @", "rn.forge.commons @", 1)
    assert run(repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": pyproject})) == []


def test_a_missing_pyproject_is_a_finding(repo) -> None:
    reported = run(repo())
    assert any("not found" in line and "pyproject.toml" in line for line in reported)


def test_an_app_may_not_take_the_tooling_layer(repo) -> None:
    """Without the flag, `rn-forge-tooling` is a layer nothing imports."""
    reported = run(repo(**{"pyproject.toml": COMPLIANT}))
    assert any("rn-forge-tooling" in line for line in reported)


def test_kiln_in_a_group_is_an_error(repo) -> None:
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": KILN_FROM_PATH})
    found = [
        f for f in run_check(rn_forge_deps.NAME, root) if f.code == "deps.kiln-in-lock"
    ]
    assert [f.severity for f in found] == [Severity.ERROR]
    assert "dependency-groups.dev" in found[0].message


def test_kilns_own_project_is_not_a_dependency() -> None:
    root = Path(__file__).resolve().parents[4]
    findings = run_check(rn_forge_deps.NAME, root)
    assert [f for f in findings if f.code == "deps.kiln-in-lock"] == []


def _lib_root(tmp_path: Path, packages: str) -> Path:
    config = tmp_path / ".rn-forge" / "kiln" / "config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        'schema_version = 1\n\n[repository]\nname = "demo"\nowner = "rn-forge"\narchetype = "python-lib"\n'
        f'\n[archetype."python-lib"]\npackages = [{packages}]\n',
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text(
        "[tool.uv]\npackage = false\n", encoding="utf-8"
    )
    return tmp_path


def test_a_python_lib_with_no_packages_has_no_required_dependency(
    tmp_path: Path,
) -> None:
    assert run(_lib_root(tmp_path, "")) == []


def test_a_python_lib_package_must_still_declare_the_required_set(
    tmp_path: Path,
) -> None:
    root = _lib_root(tmp_path, '"packages/a"')
    member = root / "packages" / "a" / "pyproject.toml"
    member.parent.mkdir(parents=True)
    member.write_text(MISSING_REQUIRED, encoding="utf-8")
    assert any("required" in line or "requires" in line for line in run(root))


def test_a_listed_web_package_with_no_directory_is_missing(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        ArchetypeName.PYTHON_WEB_APP,
        name="demo",
        backend="fastapi",
        frontend="angular",
        packages=["packages/render-engine"],
    )
    api = tmp_path / "apps" / "api" / "pyproject.toml"
    api.parent.mkdir(parents=True)
    api.write_text(WEB_COMPLIANT, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        "[tool.uv]\npackage = false\n", encoding="utf-8"
    )
    missing = [
        f
        for f in run_check(rn_forge_deps.NAME, tmp_path)
        if f.code == "deps.pyproject-missing"
    ]
    assert [str(f.path) for f in missing] == ["packages/render-engine/pyproject.toml"]


MEMBERS = ("commons", "cli", "tooling")


def _member_toml(
    name: str,
    dependencies: list[str],
    sources: dict[str, str],
    group: str = "",
) -> str:
    text = f'[project]\nname = "rn-forge-{name}"\nversion = "0.1.0"\n'
    text += "dependencies = [" + ", ".join(f'"{d}"' for d in dependencies) + "]\n"
    if group:
        text += f'\n[dependency-groups]\ndev = ["{group}"]\n'
    if sources:
        text += "\n[tool.uv.sources]\n"
        text += "".join(f"{k} = {v}\n" for k, v in sources.items())
    return text


WORKSPACE_SOURCE = "{ workspace = true }"


def _workspace_root(
    tmp_path: Path,
    *,
    tooling_cli: str | None = None,
    cli_source: str = WORKSPACE_SOURCE,
    members: tuple[str, ...] = MEMBERS,
    tooling_group: bool = True,
) -> Path:
    root = _lib_root(tmp_path, ", ".join(f'"packages/{m}"' for m in members))
    cli_dep = tooling_cli or pinned("rn-forge-cli")
    texts = {
        "commons": _member_toml("commons", [], {}),
        "cli": _member_toml(
            "cli",
            [pinned("rn-forge-commons")],
            {"rn-forge-commons": cli_source},
        ),
        "tooling": _member_toml(
            "tooling",
            [pinned("rn-forge-commons"), cli_dep],
            {
                "rn-forge-commons": WORKSPACE_SOURCE,
                "rn-forge-cli": WORKSPACE_SOURCE,
            },
            "rn-forge-tooling[x]" if tooling_group else "",
        ),
    }
    for name in members:
        member = root / "packages" / name / "pyproject.toml"
        member.parent.mkdir(parents=True, exist_ok=True)
        member.write_text(texts[name], encoding="utf-8")
    (root / "pyproject.toml").write_text(
        "[tool.uv]\npackage = false\n\n"
        '[dependency-groups]\nworkspace = ["rn-forge-commons", "rn-forge-cli", '
        '"rn-forge-tooling"]\n\n[tool.uv.sources]\n'
        + "".join(f"rn-forge-{m} = {WORKSPACE_SOURCE}\n" for m in MEMBERS),
        encoding="utf-8",
    )
    return root


def test_a_pykit_shaped_workspace_passes(tmp_path: Path) -> None:
    assert run(_workspace_root(tmp_path)) == []


def test_a_sibling_in_runtime_dependencies_still_needs_a_pinned_url(
    tmp_path: Path,
) -> None:
    reported = run(_workspace_root(tmp_path, tooling_cli="rn-forge-cli"))
    assert any(
        "rn-forge-cli" in line and "without a direct URL" in line for line in reported
    )


def test_a_non_workspace_source_for_a_member_is_still_refused(
    tmp_path: Path,
) -> None:
    root = _workspace_root(tmp_path, cli_source='{ path = "../commons" }')
    assert any("overrides an rn-forge dependency" in line for line in run(root))


def test_membership_is_by_name_not_prefix(tmp_path: Path) -> None:
    root = _workspace_root(tmp_path, members=("commons", "tooling"))
    assert any("not in this archetype's allowed set" in line for line in run(root))


def test_an_extra_on_a_member_in_a_group_may_be_bare(tmp_path: Path) -> None:
    assert run(_workspace_root(tmp_path, tooling_group=False)) == []


INDEX_TABLE = f"""
[[tool.uv.index]]
name = "rn-forge"
url = "https://rn-forge.github.io/pykit/simple/"
"""


def _ranged(commons: str | None = None, index: bool = False) -> str:
    deps = [
        commons or archetypes.requirement("rn-forge-commons"),
        archetypes.requirement("rn-forge-cli"),
        archetypes.requirement("rn-forge-tooling"),
    ]
    block = ", ".join(f'"{d}"' for d in deps)
    text = f'[project]\nname = "example"\nversion = "0.1.0"\ndependencies = [{block}]\n'
    return text + (INDEX_TABLE if index else "")


def _findings(root: Path) -> list[tuple[str, str, str | None]]:
    return [(f.code, f.message, f.path) for f in run_check(rn_forge_deps.NAME, root)]


def test_a_range_with_a_ceiling_passes(repo) -> None:
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": _ranged()})
    assert _findings(root) == []


def test_an_exact_version_passes(repo) -> None:
    floor, _, _ = archetypes.requirement("rn-forge-commons").partition(",")
    root = repo(
        ArchetypeName.PYTHON_TOOL,
        **{"pyproject.toml": _ranged(commons=floor.replace(">=", "=="))},
    )
    assert _findings(root) == []


def test_a_range_with_no_ceiling_is_refused(repo) -> None:
    floor, _, _ = archetypes.requirement("rn-forge-commons").partition(",")
    root = repo(
        ArchetypeName.PYTHON_TOOL,
        **{"pyproject.toml": _ranged(commons=floor)},
    )
    found = _findings(root)
    assert [code for code, _, _ in found] == ["deps.no-ceiling"]
    assert "rn-forge-commons" in found[0][1]


def test_a_bare_name_is_still_refused(repo) -> None:
    root = repo(
        ArchetypeName.PYTHON_TOOL,
        **{"pyproject.toml": _ranged(commons="rn-forge-commons")},
    )
    assert [code for code, _, _ in _findings(root)] == ["deps.not-direct"]


def test_the_pykit_index_is_refused(repo) -> None:
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": _ranged(index=True)})
    found = run_check(rn_forge_deps.NAME, root)
    assert [(f.code, f.severity, f.path) for f in found] == [
        ("deps.pykit-index", Severity.ERROR, "pyproject.toml")
    ]


def test_another_index_is_not_refused(repo) -> None:
    other = '\n[[tool.uv.index]]\nname = "other"\nurl = "https://example.org/simple/"\n'
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": _ranged() + other})
    assert _findings(root) == []


def test_a_floor_below_the_minimum_is_an_error(repo) -> None:
    pyproject = COMPLIANT.replace(PINNED_URL, "rn-forge-commons>=0.7.0,<0.8")
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": pyproject})
    found = run_check(rn_forge_deps.NAME, root)
    assert [(f.code, f.severity, f.path) for f in found] == [
        ("deps.below-minimum", Severity.ERROR, "pyproject.toml")
    ]
    assert "rn-forge-commons" in found[0].message
    assert "0.7.0" in found[0].message
    assert archetypes.RN_FORGE_MINIMUMS["rn-forge-commons"] in found[0].message


def test_a_git_pin_below_the_minimum_is_an_error(repo) -> None:
    tag = f"rn-forge-commons-v{archetypes.RN_FORGE_SEEDS['rn-forge-commons']}"
    pyproject = COMPLIANT.replace(f"@{tag}", "@rn-forge-commons-v0.7.0")
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": pyproject})
    found = run_check(rn_forge_deps.NAME, root)
    assert [(f.code, f.severity) for f in found] == [
        ("deps.below-minimum", Severity.ERROR)
    ]
    assert "0.7.0" in found[0].message


def test_a_floor_at_the_minimum_is_quiet_whatever_kiln_seeds(
    repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(archetypes.RN_FORGE_SEEDS, "rn-forge-commons", "99.0.0")
    minimum = archetypes.RN_FORGE_MINIMUMS["rn-forge-commons"]
    pyproject = COMPLIANT.replace(PINNED_URL, f"rn-forge-commons>={minimum},<0.9")
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": pyproject})
    assert run_check(rn_forge_deps.NAME, root) == []


def test_a_workspace_member_has_no_minimum(tmp_path: Path) -> None:
    root = _workspace_root(tmp_path, tooling_cli="rn-forge-cli>=0.1.1,<0.2")
    assert all(
        f.code != "deps.below-minimum" for f in run_check(rn_forge_deps.NAME, root)
    )


def test_below_minimum_fails_doctor_and_not_the_ownership_checks(
    rendered_copy: Callable[..., Path],
) -> None:
    root = rendered_copy(ArchetypeName.PYTHON_APP)
    pyproject = root / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    pyproject.write_text(
        text.replace(
            archetypes.requirement("rn-forge-commons"), "rn-forge-commons>=0.7.0,<0.8"
        ),
        encoding="utf-8",
    )
    bans.reconcile(root, load_config(root))

    with pytest.raises(AppException):
        doctor([root])
    assert checks.run(root, scope="ownership") == []


def test_declared_floors_reads_every_dependency_list() -> None:
    document: dict[str, object] = {
        "project": {
            "dependencies": ["rn-forge-commons>=0.11.0"],
            "optional-dependencies": {"extra": ["rn-forge-cli>=0.3.0"]},
        },
        "dependency-groups": {"dev": ["rn-forge-tooling>=0.5.0"]},
    }
    assert rn_forge_deps.declared_floors(document) == {
        "rn-forge-commons": "0.11.0",
        "rn-forge-cli": "0.3.0",
        "rn-forge-tooling": "0.5.0",
    }


def test_declared_floors_keeps_the_highest_floor() -> None:
    document: dict[str, object] = {
        "project": {
            "dependencies": ["rn-forge-commons>=0.10.0"],
            "optional-dependencies": {"extra": ["rn-forge-commons>=0.12.0"]},
        },
    }
    assert rn_forge_deps.declared_floors(document) == {"rn-forge-commons": "0.12.0"}


def test_declared_floors_reads_a_git_tag_and_extras() -> None:
    url = (
        "rn-forge-commons[pydantic] @ git+https://example.test/pykit"
        "@rn-forge-commons-v0.11.0#subdirectory=x"
    )
    document: dict[str, object] = {
        "project": {"dependencies": [url, "rn-forge-cli"]},
    }
    assert rn_forge_deps.declared_floors(document) == {"rn-forge-commons": "0.11.0"}


TOMLKIT = Replacement(
    "tomlkit",
    "rn_forge.commons.fs.documents.DocumentUtils",
    "0.11.0",
    "tomlkit",
    "rn-forge-commons",
)
STDLIB = Replacement(
    "shutil.rmtree",
    "rn_forge.commons.fs.paths.PathUtils.delete",
    "0.11.0",
    None,
    "rn-forge-commons",
)


def _replaced(
    repo,
    monkeypatch: pytest.MonkeyPatch,
    *,
    floor: str = "0.11.0",
    extra: str = "",
    entry: Replacement = TOMLKIT,
    group: str = "",
):
    monkeypatch.setattr(replacements, "load_map", lambda: (entry,))
    requirement = f"rn-forge-commons>={floor},<0.12"
    if extra:
        requirement += f'", "{extra}'
    pyproject = COMPLIANT.replace(PINNED_URL, requirement)
    root = repo(ArchetypeName.PYTHON_TOOL, **{"pyproject.toml": pyproject + group})
    return [f for f in run_check(rn_forge_deps.NAME, root) if f.code == "deps.replaced"]


def test_a_replaced_distribution_warns(repo, monkeypatch: pytest.MonkeyPatch) -> None:
    (finding,) = _replaced(repo, monkeypatch, extra="tomlkit>=0.13")
    assert finding.severity == Severity.WARNING
    for text in (
        "tomlkit",
        "rn-forge-commons",
        "rn_forge.commons.fs.documents.DocumentUtils",
    ):
        assert text in finding.message


def test_a_replaced_distribution_in_a_group_warns(
    repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = _replaced(
        repo, monkeypatch, group='\n[dependency-groups]\ndev = ["tomlkit>=0.13"]\n'
    )
    assert [f.code for f in found] == ["deps.replaced"]


def test_a_replaced_distribution_below_the_floor_is_quiet(
    repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _replaced(repo, monkeypatch, floor="0.10.0", extra="tomlkit>=0.13") == []


def test_a_stdlib_entry_never_warns(repo, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _replaced(repo, monkeypatch, extra="tomlkit>=0.13", entry=STDLIB) == []


@pytest.mark.parametrize("requirement", ["Tomlkit>=0.13", "tomlkit[extra]>=0.13"])
def test_the_distribution_is_matched_normalized(
    repo, monkeypatch: pytest.MonkeyPatch, requirement: str
) -> None:
    assert len(_replaced(repo, monkeypatch, extra=requirement)) == 1


def test_an_error_free_run_stays_exit_zero(
    repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    (finding,) = _replaced(repo, monkeypatch, extra="tomlkit>=0.13")
    assert not finding.is_error


def _root_with_project(tmp_path: Path, archetype: str, **options: object) -> Path:
    from tests.conftest import write_config

    write_config(tmp_path, archetype, **options)
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    return tmp_path


def test_a_virtual_root_with_a_project_table_is_an_error(tmp_path: Path) -> None:
    root = _root_with_project(tmp_path, ArchetypeName.PYTHON_LIB, packages=[])

    findings = run_check(rn_forge_deps.NAME, root)

    (finding,) = [f for f in findings if f.code == "deps.root-project"]
    assert finding.severity == Severity.ERROR
    assert str(finding.path) == "pyproject.toml"


def test_a_package_root_project_table_is_fine(tmp_path: Path) -> None:
    root = _root_with_project(tmp_path, ArchetypeName.PYTHON_APP)

    findings = run_check(rn_forge_deps.NAME, root)

    assert not [f for f in findings if f.code == "deps.root-project"]


def _internal_root(tmp_path: Path, package_dependencies: str = "") -> Path:
    root = _web_root(tmp_path, WEB_COMPLIANT)
    config = root / ".rn-forge" / "kiln" / "config.toml"
    config.write_text(
        config.read_text(encoding="utf-8") + 'packages = ["packages/render-engine"]\n',
        encoding="utf-8",
    )
    api = root / "apps" / "api" / "pyproject.toml"
    api.write_text(
        WEB_COMPLIANT.rstrip("\n")[:-1]
        + ', "render-engine"]\n\n[tool.uv.sources]\n'
        + "render-engine = { workspace = true }\n",
        encoding="utf-8",
    )
    package = root / "packages" / "render-engine" / "pyproject.toml"
    package.parent.mkdir(parents=True)
    package.write_text(
        '[project]\nname = "render-engine"\nversion = "0.0.0"\n'
        f"dependencies = [{package_dependencies}]\n",
        encoding="utf-8",
    )
    return root


def test_the_api_may_depend_on_an_internal_package(tmp_path: Path) -> None:
    assert run(_internal_root(tmp_path)) == []


def test_an_internal_package_takes_only_allowed_rn_forge_libraries(
    tmp_path: Path,
) -> None:
    root = _internal_root(tmp_path, f'"{pinned("rn-forge-tooling")}"')
    findings = run_check(rn_forge_deps.NAME, root)
    assert any(
        f.code.startswith(f"{rn_forge_deps.CODE}.")
        and "packages/render-engine/pyproject.toml" in str(f)
        for f in findings
    )
