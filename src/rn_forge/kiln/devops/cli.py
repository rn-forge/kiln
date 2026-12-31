"""The `kiln-devops` console script."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn

from packaging.utils import canonicalize_name

from rn_forge.kiln.devops import (
    ci,
    consumer,
    dist,
    evidence,
    failure,
    git,
    github,
    integration,
    licenses,
    lockfiles,
    notes,
    nx,
    package_json,
    proc,
    publishable,
    quick,
    requirements,
    site,
    sonar,
    tested,
    umbrella,
    uv,
    verify_release,
)


class _Parser(argparse.ArgumentParser):
    """An `ArgumentParser` whose usage errors read like every other failure."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(failure.fail(message, 2))


class _InputError(Exception):
    """An input no handler can work with."""


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="kiln-devops",
        description="Plan and run a workspace's CI pipeline from its own manifests.",
    )
    parser.set_defaults(validate=_unchecked)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="print `$GITHUB_OUTPUT` lines for the run")
    plan.set_defaults(func=_plan)
    plan.add_argument("base", nargs="?", default="", metavar="BASE")
    docs_only = commands.add_parser(
        "docs-only",
        help="print whether a change touches only documentation, as a `$GITHUB_OUTPUT` line",
    )
    docs_only.set_defaults(func=_docs_only)
    docs_only.add_argument("base", nargs="?", default="", metavar="BASE")
    releasable = commands.add_parser(
        "releasable", help="print the NAMEs whose checks all passed"
    )
    releasable.set_defaults(func=_releasable)
    releasable.add_argument("ok_dir", metavar="OK_DIR")
    releasable.add_argument("names", nargs="*", metavar="NAME")
    commands.add_parser(
        "released", help="print `name dir module version` per tag at HEAD"
    ).set_defaults(func=_released)
    smoke = commands.add_parser(
        "smoke", help="install one extra from built wheels and import it"
    )
    smoke.set_defaults(func=_smoke)
    smoke.add_argument("package", metavar="PACKAGE")
    smoke.add_argument("extra", nargs="?", default="", metavar="EXTRA")
    services = commands.add_parser(
        "integration", help="run one package's tests against its service containers"
    )
    services.set_defaults(func=_integration)
    services.add_argument("package", metavar="PACKAGE")
    services.add_argument(
        "--coverage",
        action="store_true",
        help="write the run's coverage data under the workspace root",
    )
    verify = commands.add_parser(
        "verify-release",
        help="install each released version from its registry and import it",
    )
    verify.set_defaults(func=_verify_release, validate=_check_tag)
    verify.add_argument("--source", required=True, choices=["pypi", "git"])
    verify.add_argument(
        "tag",
        nargs="?",
        default=None,
        metavar="TAG",
        help="the release tag of a single-package repository; omit to read the tags at HEAD",
    )
    commands.add_parser(
        "adapters", help="check each declared adapter has a module and an extra"
    ).set_defaults(func=_adapters)
    commands.add_parser(
        "sonar-target",
        help="print the `$GITHUB_OUTPUT` line with the Sonar branch argument",
    ).set_defaults(func=_sonar_target)
    local = commands.add_parser(
        "sonar-local",
        help="run the coverage tests and scan the checked-out branch on SonarCloud",
    )
    local.set_defaults(func=_sonar_local)
    local.add_argument("--dry-run", action="store_true")
    local.add_argument("--branch", default=None, metavar="NAME")
    state = commands.add_parser(
        "release-state", help="print the release's state as `$GITHUB_OUTPUT` lines"
    )
    state.set_defaults(func=_release_state, validate=_check_tag)
    state.add_argument("tag", metavar="TAG")
    source = commands.add_parser(
        "release-source", help="check out the tag when it exists and print its commit"
    )
    source.set_defaults(func=_release_source, validate=_check_tag)
    source.add_argument("tag", metavar="TAG")
    publish = commands.add_parser(
        "release-publish", help="publish the GitHub release unless it is published"
    )
    publish.set_defaults(func=_release_publish, validate=_check_publish)
    publish.add_argument("tag", metavar="TAG")
    publish.add_argument("--title", required=True)
    publish.add_argument("--target", required=True, metavar="SHA")
    publish.add_argument("--notes-file", default=None, metavar="FILE")
    publish.add_argument("--upload", choices=["pypi", "testpypi"], default=None)
    publish.add_argument("files", nargs="+", metavar="FILE")
    changelog = commands.add_parser(
        "notes", help="print a version's section of a changelog"
    )
    changelog.set_defaults(func=_notes, validate=_check_notes)
    changelog.add_argument("changelog", metavar="CHANGELOG")
    changelog.add_argument("version", metavar="VERSION")
    stamp = commands.add_parser(
        "changelog", help="move the [Unreleased] section under a version's heading"
    )
    stamp.set_defaults(func=_changelog, validate=_check_changelog)
    stamp.add_argument("changelog", metavar="CHANGELOG")
    stamp.add_argument("version", metavar="VERSION")
    bump = commands.add_parser(
        "bump", help="bump a package's version and stamp its changelog"
    )
    bump.set_defaults(func=_bump, validate=_check_bump)
    bump.add_argument("changelog", metavar="CHANGELOG")
    bump.add_argument("bump", metavar="BUMP")
    bump.add_argument("--package", default=None, metavar="NAME")
    listing = commands.add_parser(
        "publishable", help="print the Nx projects tagged `publishable`"
    )
    listing.set_defaults(func=_publishable)
    mode = listing.add_mutually_exclusive_group()
    mode.add_argument("--dirs", action="store_true", help="print `project dir`")
    mode.add_argument(
        "--one-version", action="store_true", help="print the one shared version"
    )
    mode.add_argument(
        "--ordered",
        action="store_true",
        help="print `name version dir package`, dependencies first",
    )
    resolve = commands.add_parser(
        "dist-resolve", help="rewrite `workspace:` ranges in a dist package.json"
    )
    resolve.set_defaults(func=_dist_resolve)
    resolve.add_argument("dist_dir", metavar="DIST_DIR")
    check = commands.add_parser(
        "dist-verify", help="fail when a dist package.json is not publishable"
    )
    check.set_defaults(func=_dist_verify)
    check.add_argument("dist_dir", metavar="DIST_DIR")
    assemble = commands.add_parser(
        "site-assemble", help="assemble the docs site from compodoc and storybook"
    )
    assemble.set_defaults(func=_site_assemble)
    assemble.add_argument("site_dir", nargs="?", default=None, metavar="SITE_DIR")
    smoke_consumer = commands.add_parser(
        "consumer", help="install a packed library per peer cell and smoke-test it"
    )
    smoke_consumer.set_defaults(func=_consumer)
    smoke_consumer.add_argument("project_root", metavar="PROJECT_ROOT")
    smoke_consumer.add_argument("--cell", default=None)
    policy = commands.add_parser(
        "licenses", help="fail when a dependency's licence matches the deny list"
    )
    policy.set_defaults(func=_licenses)
    policy.add_argument("--format", required=True, choices=["pip-licenses", "pnpm"])
    policy.add_argument("--deny", action="append", default=None, metavar="PATTERN")
    policy.add_argument("--ignore", action="append", default=[], metavar="PACKAGE")
    ranges = commands.add_parser(
        "requirements", help="fail when members depend on each other by exact pin"
    )
    ranges.set_defaults(func=_requirements)
    ranges.add_argument("--root", default=".", metavar="DIR")
    ranges.add_argument(
        "--stack",
        choices=["python", "node"],
        default="python",
        help="node reads `pnpm ls -r --depth -1 --json` from stdin"
        " and `nx.json` under --root",
    )
    release_all = commands.add_parser(
        "umbrella", help="create a GitHub release for the newest shipped release page"
    )
    release_all.set_defaults(func=_umbrella, validate=_check_umbrella)
    release_all.add_argument("--releases", default="docs/releases", metavar="DIR")
    release_all.add_argument("--sha", required=True, metavar="SHA")
    release_all.add_argument("--dry-run", action="store_true")
    release_all.add_argument("--evidence", action="store_true")
    one = commands.add_parser(
        "upgrade-package", help="upgrade one package in the lock files and install"
    )
    one.set_defaults(func=_upgrade_package, validate=_check_upgrade)
    one.add_argument("packages", nargs="*", metavar="PACKAGE")
    proof = commands.add_parser(
        "evidence", help="read a release run's security controls"
    )
    steps = proof.add_subparsers(dest="evidence_command", required=True)
    collect = steps.add_parser(
        "collect", help="write security-evidence.json and print its table"
    )
    collect.set_defaults(func=_evidence_collect, validate=_check_collect)
    collect.add_argument("--run", required=True, metavar="ID")
    collect.add_argument("--attempt", default="1", metavar="N")
    collect.add_argument("--sha", required=True, metavar="SHA")
    collect.add_argument("--controls", required=True, metavar="FILE")
    collect.add_argument("--out", default="security-evidence.json", metavar="FILE")
    render = steps.add_parser(
        "render", help="write a release's evidence page from a run's record"
    )
    render.set_defaults(func=_evidence_render, validate=_check_render)
    render.add_argument("--run", required=True, metavar="ID")
    render.add_argument("--release", required=True, metavar="N")
    render.add_argument("--releases", default="docs/releases", metavar="DIR")
    memory = commands.add_parser(
        "tested", help="remember the code on which every test has passed"
    )
    memory.set_defaults(func=_tested, validate=_check_tested)
    memory.add_argument("action", choices=["key", "suites", "store"])
    memory.add_argument("fingerprint", nargs="?", default="", metavar="FINGERPRINT")
    memory.add_argument(
        "--quick",
        action="store_true",
        help="with `suites`, leave out the tests marked `slow`",
    )
    filtering = commands.add_parser(
        "quick-filter",
        help="print the pytest `-m` expression that leaves out the slow tests",
    )
    filtering.set_defaults(func=_quick_filter, validate=_check_quick_filter)
    filtering.add_argument("directory", nargs="?", default=".", metavar="DIR")
    return parser


def _checked(pattern: str, kind: str, value: str) -> str:
    if re.fullmatch(pattern, value) is None:
        raise ValueError(f"invalid {kind} '{value}'")
    return value


def _inside(value: str, *roots: str) -> str:
    """Return the resolved `value` when it is at or below one of `roots`."""
    resolved = os.path.realpath(value)
    for root in map(os.path.realpath, roots):
        if resolved == root or resolved.startswith(root + os.sep):
            return resolved
    raise ValueError(f"'{value}' is outside the working directory")


def _unchecked(args: argparse.Namespace) -> None:
    """Accept the arguments of a subcommand that has nothing to check."""


def _check_tag(args: argparse.Namespace) -> None:
    if args.tag is not None:
        args.tag = _checked(r"[A-Za-z0-9][A-Za-z0-9._+-]*", "tag", args.tag)


def _check_publish(args: argparse.Namespace) -> None:
    cwd = os.getcwd()
    _check_tag(args)
    args.target = _checked(r"[0-9a-f]{7,40}", "target", args.target)
    args.title = _checked(r"[^\x00-\x1f\x7f-][^\x00-\x1f\x7f]*", "title", args.title)
    args.files = [_inside(f, cwd) for f in args.files]
    if args.notes_file:
        args.notes_file = _inside(args.notes_file, cwd, tempfile.gettempdir())


def _check_umbrella(args: argparse.Namespace) -> None:
    args.sha = _checked(r"[0-9a-f]{7,40}", "sha", args.sha)
    args.releases = _inside(args.releases, os.getcwd())


def _check_collect(args: argparse.Namespace) -> None:
    args.run = int(_checked(r"[0-9]+", "run", args.run))
    args.attempt = int(_checked(r"[0-9]+", "attempt", args.attempt))
    args.sha = _checked(r"[0-9a-f]{7,40}", "sha", args.sha)


def _check_render(args: argparse.Namespace) -> None:
    args.run = int(_checked(r"[0-9]+", "run", args.run))
    args.release = int(_checked(r"[0-9]+", "release", args.release))
    args.releases = _inside(args.releases, os.getcwd())


def _check_notes(args: argparse.Namespace) -> None:
    args.changelog = _inside(args.changelog, os.getcwd())


def _check_changelog(args: argparse.Namespace) -> None:
    args.changelog = _inside(args.changelog, os.getcwd())
    args.version = _checked(
        r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.+-]+)?", "version", args.version
    )


def _check_bump(args: argparse.Namespace) -> None:
    args.changelog = _inside(args.changelog, os.getcwd())


def _check_upgrade(args: argparse.Namespace) -> None:
    if len(args.packages) != 1:
        raise ValueError("pass one package: task deps:upgrade -- <package>")
    if args.packages[0].startswith("-"):
        raise ValueError(f"'{args.packages[0]}' is an option, not a package name")


def _check_tested(args: argparse.Namespace) -> None:
    if args.action == "store" and not args.fingerprint:
        raise ValueError("store needs the fingerprint that `key` printed")


def _check_quick_filter(args: argparse.Namespace) -> None:
    args.directory = _inside(args.directory, os.getcwd())


def _validate(args: argparse.Namespace) -> None:
    """Replace each argument that reaches a command or a file with its checked value.

    Raises:
        ValueError: With the message to print when an argument is not allowed.
    """
    args.validate(args)


def _upload(args: argparse.Namespace) -> None:
    name, _, version = args.tag.rpartition("-v")
    host = "test.pypi.org" if args.upload == "testpypi" else "pypi.org"
    indexed = github.indexed_files(host, name, version)
    for command in github.upload_commands(
        args.upload, name, version, args.files, indexed
    ):
        github.run(command)


def _release_source(args: argparse.Namespace) -> int:
    print(f"sha={github.release_source(args.tag)}")
    return 0


def _release_state(args: argparse.Namespace) -> int:
    tag: str = args.tag
    status = github.release_status(tag)
    tagged = github.remote_tag_exists(tag)
    for line in github.output_lines(github.release_state(tag, status, tagged)):
        print(line)
    if status is github.ReleaseStatus.PUBLISHED:
        github.already_published(tag)
    return 0


def _release_publish(args: argparse.Namespace) -> int:
    tag: str = args.tag
    upload: str | None = args.upload
    if upload == "testpypi":
        _upload(args)
        return 0
    status = github.release_status(tag)
    tagged = github.remote_tag_exists(tag)
    assets = [f for f in args.files if not f.endswith(".publish.attestation")]
    commands = github.publish_commands(
        tag, args.title, args.target, assets, status, tagged, args.notes_file
    )
    if not commands:
        github.already_published(tag)
    elif upload:
        _upload(args)
    for command in commands:
        github.run(command)
    return 0


def _notes(args: argparse.Namespace) -> int:
    try:
        text = Path(args.changelog).read_text(encoding="utf-8")
        print(notes.changelog_section(text, args.version))
    except OSError as error:
        return failure.fail(str(error), 2)
    except ValueError as error:
        return failure.fail(str(error), 1)
    return 0


def _changelog(args: argparse.Namespace) -> int:
    path = Path(args.changelog)
    try:
        notes.stamp_changelog(path, args.version)
    except OSError as error:
        return failure.fail(f"{path}: {error}", 2)
    except ValueError as error:
        return failure.fail(f"{path}: {error}", 1)
    return 0


def _bump(args: argparse.Namespace) -> int:
    bump: str = args.bump
    if bump not in ("patch", "minor", "major") and not re.fullmatch(
        r"[0-9]+\.[0-9]+\.[0-9]+", bump
    ):
        return failure.fail("pass patch, minor, major or x.y.z", 2)
    path = Path(args.changelog)
    package = ["--package", args.package] if args.package else []
    if path.exists():
        try:
            notes.unreleased_check(path)
        except OSError as error:
            return failure.fail(str(error), 2)
        except ValueError as error:
            return failure.fail(str(error), 1)
    flag = ["--bump", bump] if bump in ("patch", "minor", "major") else [bump]
    try:
        proc.run(["uv", "version", *flag, *package], check=True)
        version = proc.run(
            ["uv", "version", "--short", *package], capture=True, check=True
        ).stdout.strip()
    except subprocess.CalledProcessError:
        return failure.fail("uv version failed")
    if path.exists():
        return _changelog(argparse.Namespace(changelog=path, version=version))
    return 0


def _publishable(args: argparse.Namespace) -> int:
    try:
        projects = publishable.find(Path.cwd())
    except (OSError, ValueError) as error:
        return failure.fail(str(error), 2)
    if args.one_version:
        versions = list(dict.fromkeys(p.version for p in projects))
        if len(versions) != 1:
            return failure.fail(
                "Expected one version across the publishable projects,"
                f" found: {', '.join(versions) or 'none'}",
                annotation=True,
            )
        print(versions[0])
    elif args.ordered:
        try:
            for p in publishable.ordered(projects):
                print(p.name, p.version, p.dir, p.package)
        except publishable.CycleError as error:
            return failure.fail(str(error), annotation=True)
    else:
        for p in projects:
            print(p.name, p.dir if args.dirs else p.version)
    return 0


def _read_manifest(dist_dir: str) -> tuple[Path, dict[str, Any]] | None:
    path = Path.cwd() / dist_dir / "package.json"
    try:
        return path, package_json.read(path.parent)
    except (OSError, ValueError) as error:
        failure.fail(f"Could not read/parse {path} ({error})", 2)
        return None


def _dist_resolve(args: argparse.Namespace) -> int:
    read = _read_manifest(args.dist_dir)
    if read is None:
        return 2
    path, manifest = read
    root = Path.cwd()
    shown = f"{args.dist_dir}/package.json"
    try:
        resolved, changed = dist.resolve(
            manifest, lambda: {p.name: p.version for p in nx.packages(root).values()}
        )
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        return failure.fail(str(error))
    if changed:
        path.write_text(json.dumps(resolved, indent=2) + "\n", encoding="utf-8")
        print(f"Resolved workspace: protocol dependencies in {shown}")
    else:
        print(f"No workspace: protocol dependencies found in {shown}")
    return 0


def _dist_verify(args: argparse.Namespace) -> int:
    read = _read_manifest(args.dist_dir)
    if read is None:
        return 2
    found = dist.problems(read[1])
    if found:
        lines = "\n".join(f"  - {problem}" for problem in found)
        return failure.fail(
            f"Dist manifest verification failed for {args.dist_dir}:\n\n{lines}"
        )
    print(f"Dist manifest verification passed for {args.dist_dir}")
    return 0


def _site_assemble(args: argparse.Namespace) -> int:
    root = Path.cwd()
    target = Path(args.site_dir) if args.site_dir else Path("dist/site")
    repository = os.environ.get("GITHUB_REPOSITORY", "").partition("/")[2]
    try:
        ws = nx.workspace(root)
        projects = {
            target: [
                (name, project.root)
                for name, project in sorted(ws.items())
                if target in project.targets
            ]
            for target in ("compodoc", "build-storybook")
        }
        site.assemble(root, root / target, projects, repository or None)
    except (OSError, subprocess.CalledProcessError) as error:
        return failure.fail(str(error))
    return 0


def _consumer(args: argparse.Namespace) -> int:
    return consumer.run(Path.cwd(), args.project_root, args.cell)


def _licenses(args: argparse.Namespace) -> int:
    deny = args.deny if args.deny is not None else licenses.DEFAULT_DENY
    try:
        offenders = licenses.run(sys.stdin.read(), args.format, deny, args.ignore)
    except ValueError as error:
        return failure.fail(str(error), 2)
    for line in offenders:
        failure.fail(line)
    return 1 if offenders else 0


def _requirements(args: argparse.Namespace) -> int:
    try:
        if args.stack == "node":
            problems = requirements.check_node(
                json.load(sys.stdin),
                fixed=requirements.release_is_fixed(Path(args.root)),
            )
        else:
            problems = requirements.check(Path(args.root))
    except (FileNotFoundError, ValueError) as error:
        return failure.fail(str(error), 2)
    for line in problems:
        failure.fail(line)
    return 1 if problems else 0


def _umbrella(args: argparse.Namespace) -> int:
    try:
        return umbrella.run(Path(args.releases), args.sha, args.dry_run, args.evidence)
    except FileNotFoundError as error:
        return failure.fail(str(error), 2)


def _evidence_collect(args: argparse.Namespace) -> int:
    try:
        controls = evidence.load_controls(Path(args.controls))
        record = evidence.collect(controls, args.run, args.attempt, args.sha)
    except ValueError as error:
        return failure.fail(str(error), 2)
    Path(args.out).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(evidence.table(record))
    return 0


def _evidence_render(args: argparse.Namespace) -> int:
    try:
        page = evidence.render_page(args.run, args.release, Path(args.releases))
    except ValueError as error:
        return failure.fail(str(error), 2)
    print(page, file=sys.stderr)
    return 0


def _upgrade_package(args: argparse.Namespace) -> int:
    return lockfiles.upgrade(Path.cwd(), args.packages[0])


def _tested(args: argparse.Namespace) -> int:
    root = Path.cwd()
    if args.action == "key":
        if not os.environ.get("CI") and not os.environ.get("PYTEST_ADDOPTS"):
            key = tested.fingerprint(root)
            if key is not None:
                print("passed" if tested.passed(root, key) else key)
    elif args.action == "suites":
        return _suites(root, args.quick)
    elif not tested.store(root, args.fingerprint):
        print("The code changed while the tests ran, so this pass is not remembered.")
    return 0


def _suites(root: Path, leave_out_slow: bool) -> int:
    print(
        "Skipped the tests: every one has already passed on this code."
        " To run them, use: task test"
    )
    if not (root / uv.MANIFEST).is_file():
        return 0
    try:
        suites = uv.load_workspace(root).suites
    except ValueError as error:
        raise _InputError(str(error)) from error
    if suites:
        print(f"Running the suites this repository declares: {', '.join(suites)}")
    sys.stdout.flush()
    status = 0
    for arguments in suites.values():
        if leave_out_slow:
            arguments = [*arguments, "-m", _marker_filter(root, arguments)]
        done = proc.run(["uv", "run", "pytest", *arguments], cwd=root)
        # pytest exits 5 when the filter leaves no test.
        if not (leave_out_slow and done.returncode == 5):
            status = status or done.returncode
    return status


def _marker_filter(directory: Path, arguments: list[str] | None = None) -> str:
    try:
        return quick.marker_filter(directory, arguments or [])
    except ValueError as error:
        raise _InputError(str(error)) from error


def _quick_filter(args: argparse.Namespace) -> int:
    print(_marker_filter(Path(args.directory)))
    return 0


def _workspace() -> ci.Workspace:
    try:
        return uv.load_workspace(uv.find_root(Path.cwd()))
    except (FileNotFoundError, ValueError) as error:
        raise _InputError(str(error)) from error


def _member(workspace: ci.Workspace, name: str) -> ci.Package:
    package = workspace.packages.get(canonicalize_name(name))
    if package is None:
        raise _InputError(f"unknown package '{name}'")
    return package


def _plan(args: argparse.Namespace) -> int:
    workspace = _workspace()
    base: str = args.base
    changed: list[str] | None = None
    if base:
        if git.usable_base(workspace.root, base):
            changed = git.changed_files(workspace.root, base)
        else:
            print(
                f"base {base} is not a commit or an ancestor of HEAD; selecting all packages",
                file=sys.stderr,
            )
    for line in github.output_lines(ci.plan(workspace, changed)):
        print(line)
    return 0


def _docs_only(args: argparse.Namespace) -> int:
    root = Path.cwd()
    base: str = args.base
    result = False
    if base and git.usable_base(root, base):
        roots = [p.root for p in nx.workspace(root).values()]
        result = ci.docs_only(git.changed_files(root, base), roots)
    print(f"docs-only={'true' if result else 'false'}")
    return 0


def _releasable(args: argparse.Namespace) -> int:
    workspace = _workspace()
    ok, blocked = ci.releasable(workspace.packages, Path(args.ok_dir), args.names)
    for name in blocked:
        print(
            f"not releasing {name}: a check or a prerequisite failed", file=sys.stderr
        )
    for name in ok:
        print(name)
    return 0


def _released(_: argparse.Namespace) -> int:
    workspace = _workspace()
    for found in ci.released(workspace, git.tags_at_head(workspace.root)):
        print(found.name, found.dir, found.module, found.version)
    return 0


def _smoke(args: argparse.Namespace) -> int:
    workspace = _workspace()
    package = _member(workspace, args.package)
    extras = package.smoke.extras if package.smoke else {}
    if args.extra and args.extra not in extras:
        raise _InputError(
            f"package '{args.package}' declares no smoke extra '{args.extra}'"
        )
    return uv.smoke(workspace, args.package, args.extra)


def _integration(args: argparse.Namespace) -> int:
    workspace = _workspace()
    package = _member(workspace, args.package)
    return integration.run(
        package,
        integration.subprocess_runner,
        workspace.pytest_args,
        coverage_root=workspace.root if args.coverage else None,
    )


def _adapters(_: argparse.Namespace) -> int:
    problems = uv.check_adapters(_workspace())
    for problem in problems:
        failure.fail(problem)
    return 1 if problems else 0


def _verify_release(args: argparse.Namespace) -> int:
    workspace = _workspace()
    url = os.environ.get("REPOSITORY_URL", "")
    if args.source == "git" and not url:
        return failure.fail("REPOSITORY_URL is not set", 2)
    if args.tag:
        if len(workspace.packages) != 1:
            raise _InputError(
                "TAG needs a single-package repository;"
                f" this one has {len(workspace.packages)} packages"
            )
        (package,) = workspace.packages.values()
        found = [
            ci.Release(
                package.name,
                package.dir,
                package.module,
                args.tag.removeprefix("v"),
                args.tag,
            )
        ]
    else:
        found = ci.released(workspace, git.tags_at_head(workspace.root))
    status = 0
    for release in found:
        spec = verify_release.Spec(
            release.name,
            release.module,
            release.version,
            release.tag,
            args.source,
            url,
            release.dir,
        )
        status = verify_release.run(spec, integration.subprocess_runner) or status
    return status


def _sonar_target(_: argparse.Namespace) -> int:
    try:
        print(github.sonar_target())
    except KeyError as error:
        return failure.fail(f"{error.args[0]} is not set", 2)
    except ValueError as error:
        return failure.fail(str(error), 2)
    return 0


def _sonar_local(args: argparse.Namespace) -> int:
    return sonar.run(args.branch, args.dry_run)


def main(argv: list[str] | None = None) -> int:
    """Run a subcommand and return its exit status.

    Args:
        argv: The arguments after the program name; `sys.argv[1:]` when omitted.

    Returns:
        2 for bad input or usage and 1 for a finding, or a child process's own
        status; 0 on success.
    """
    args = _parser().parse_args(argv)
    try:
        _validate(args)
    except ValueError as error:
        return failure.fail(str(error), 2)
    handler: Callable[[argparse.Namespace], int] = args.func
    try:
        return handler(args)
    except _InputError as error:
        return failure.fail(str(error), 2)
