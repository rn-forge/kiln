from __future__ import annotations

from rn_forge.kiln.utils import versions

CLI_GIT = (
    "rn-forge-cli @ git+https://github.com/rn-forge/pykit@rn-forge-cli-v0.1.3"
    "#subdirectory=packages/rn-forge-cli"
)


def test_floor_reads_a_range_a_pin_and_a_url() -> None:
    examples = {
        "rn-forge-commons>=0.9.0,<0.10": "0.9.0",
        "rn-forge-web[auth]==0.3.1": "0.3.1",
        CLI_GIT: "0.1.3",
        "rn-forge-commons": None,
        "rn-forge-commons<0.10": None,
    }
    assert {entry: versions.floor(entry) for entry in examples} == examples


def test_ceiling_is_the_next_breaking_version() -> None:
    assert versions.ceiling("0.7.0") == "0.8"
    assert versions.ceiling("0.1.1") == "0.2"
    assert versions.ceiling("1.4.2") == "2"


def test_floor_reads_a_compatible_release() -> None:
    assert versions.floor("rn-forge-cli~=0.2.1") == "0.2.1"


def test_floor_of_an_unparseable_requirement_is_none() -> None:
    assert versions.floor("not a requirement ][") is None


def test_floor_ignores_a_non_git_url() -> None:
    assert versions.floor("x @ https://example.test/x.whl") is None


def test_keys_compare_padded_and_prerelease_versions() -> None:
    assert versions.key("0.10") == versions.key("0.10.0")
    assert versions.key("1.0.0rc1") < versions.key("1.0.0")


def test_has_ceiling_counts_upper_and_exact_clauses() -> None:
    for text in ("a<1", "a<=1", "a==1.0", "a>=0.1,<0.2"):
        assert versions.has_ceiling(text), text
    for text in ("a>=0.1", "a~=0.1", "a"):
        assert not versions.has_ceiling(text), text


def test_specifier_is_empty_without_one() -> None:
    assert versions.specifier("a") == ""
    assert versions.specifier("a>=1") == ">=1"


def test_git_url_and_pinning() -> None:
    url = versions.git_url(CLI_GIT)
    assert url is not None
    assert url.startswith("git+https://github.com/rn-forge/pykit@")
    assert versions.is_pinned_git(url)
    assert not versions.is_pinned_git("git+https://h/o/r")


def test_npm_range_reads_the_three_operators() -> None:
    assert versions.npm_range("^23.1.0") == ("^", "23.1.0")
    assert versions.npm_range("~1.2.3") == ("~", "1.2.3")
    assert versions.npm_range(">=1.2.3") == (">=", "1.2.3")
    assert versions.npm_range("1.2.3") == ("", "1.2.3")
    for spec in ("latest", "workspace:^", "^1.2"):
        assert versions.npm_range(spec) is None
