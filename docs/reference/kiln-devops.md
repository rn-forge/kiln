# kiln-devops subcommands

A CI workflow has to make decisions: which packages a change affects, whether a
version is already released, which checks must pass before a release. Written as
shell inside a workflow, that logic would be hard to test, and every fix would
change a generated file in every repository. So it lives in `kiln-devops`, the
*planner*, a command line program that ships inside kiln.

CI calls it, and you rarely do. The workflow runs a `task` command, such as
`task ci:plan`, and that task runs `kiln-devops`. A few commands you run
yourself use it too, such as `task version`, `task lint` and `task sonar:local`.
Read this page when:

- CI tested more or fewer packages than you expected
- a CI step failed with a message that starts with `kiln-devops: `
- you want to [declare](#what-a-repository-declares) a test service, an extra
  test suite or a *smoke test*, which installs the built package and imports
  it

[CI](../architecture/ci.md) explains the workflow around it.

The planner comes from the *pinned* kiln, the version your repository names in
`[kiln] ref`. The tasks run it with `uvx`, outside your project's own
environment. kiln's own repository runs it with `uv run`
([ADR-0017](../adr/ADR-0017.md)).

## An example

Take a uv workspace, one repository with several Python packages, called
*members*. `shop-api` depends on `shop-core` and its tests need a database.
`shop-cli` depends on neither.

```toml
# pyproject.toml
[tool.uv.workspace]
members = ["packages/*"]
```

```toml
# packages/api/pyproject.toml
[project]
name = "shop-api"
version = "1.0.0"
dependencies = ["shop-core>=1.0"]

[tool.workspace-ci.integration.postgres]
image = "postgres:17"
```

On a branch that changes one file in `packages/core`, `kiln-devops plan main`
compares the branch with `main` and prints:

```text
release-order=["shop-core", "shop-api"]
packages=[{"name": "shop-core", "dir": "packages/core"}, {"name": "shop-api", "dir": "packages/api"}]
integration=[{"name": "shop-api", "dir": "packages/api", "services": ["postgres"], "marker": "shop-api.integration"}]
smoke=[{"name": "shop-core", "extra": "", "marker": "shop-core.smoke"}, {"name": "shop-api", "extra": "", "marker": "shop-api.smoke"}]
suites=[]
pytest-args=
docs=false
```

The planner selected `shop-core`, which changed, and `shop-api`, which depends
on it, but not `shop-cli`. The lists are in release order, so a package comes
after those it depends on. CI starts one test job for each row of `packages`,
one with a database for the row of `integration`, and so on. A `marker` is the
name of a file that CI leaves when that check passes, so that a release can tell
it did. [The `plan` outputs](#the-plan-outputs) explains each line.

To see what CI would select in your own Python repository, run
`BASE=main task ci:plan`.

## The subcommands

The last column names the `task` that calls each one. A `node-lib` is a
repository of JavaScript libraries built with Nx.

| Subcommand | Does | Called by |
| -- | -- | -- |
| `plan` | [Selects the packages a change affects](#plan) | `ci:plan` |
| `smoke` | [Installs a built package and imports it](#smoke) | `ci:smoke` |
| `integration` | [Runs tests against service containers](#integration) | `ci:integration` |
| `adapters` | [Checks a package's optional modules](#adapters) | `ci:adapters` |
| `requirements` | [Checks how members depend on each other](#requirements) | `ci:internal-ranges` |
| `releasable` | [Lists the packages that may be released](#releasable) | `ci:release:build`, `ci:release:publish` |
| `released` | [Lists the packages released at this commit](#released) | `ci:docs:publish` |
| `release-state` | [Says how far a release got](#release-state) | `ci:release:state`, `ci:release:build` |
| `release-source` | [Checks out the commit to release](#release-source) | `ci:release:source` |
| `release-publish` | [Publishes a release](#release-publish) | `ci:release:publish` |
| `verify-release` | [Installs a published release](#verify-release) | `ci:verify-release` |
| `notes` | [Prints a version's changelog section](#notes) | `version` (`node-lib`), `ci:release:publish`, `ci:release:github` |
| `changelog` | [Gives the unreleased notes a version](#changelog) | `version` (`node-lib`) |
| `bump` | [Raises a version and its changelog](#bump) | `version` (Python) |
| `docs-only` | [Says if a change is only documentation](#docs-only) | `ci:changes` |
| `publishable` | [Lists the projects you publish](#publishable) | `version`, `ci:release:sbom` (`node-lib`) |
| `dist-resolve` | [Fixes the version ranges of a built package](#dist-resolve) | `ci:dist:resolve` |
| `dist-verify` | [Checks a built package's manifest](#dist-verify) | `ci:dist:verify` |
| `consumer` | [Tries a packed library as its users would](#the-consumer-matrix) | `ci:consumer` |
| `site-assemble` | [Completes the docs site](#site-assemble) | `ci:docs:site` |
| `licenses` | [Fails on a denied licence](#licenses) | `lint` |
| `upgrade-package` | [Upgrades one locked package](#upgrade-package) | `deps:upgrade` |
| `sonar-target` | [Prints the branch for CI's Sonar scan](#sonar-target) | `ci:sonar:target` |
| `sonar-local` | [Scans your branch from your machine](#sonar-local) | `sonar:local` |
| `tested` | [Remembers the code on which every test passed](#tested) | `workspace:test`, `workspace:test:quick` |
| `quick-filter` | [Prints the filter that leaves out slow tests](#quick-filter) | `python:test` |
| `umbrella` | [Creates the GitHub release of a release page](#umbrella) | `ci:release:umbrella` |
| `evidence collect` | [Records a run's security results](#evidence-collect) | `ci:release:evidence` |
| `evidence render` | [Turns that record into a page](#evidence-render) | `release:evidence` |

### When a subcommand fails

| Status | Means |
| -- | -- |
| 0 | It worked, or there was nothing to do. |
| 1 | A check found a problem, or a step did not work: a service never became ready, or `uv version` failed. |
| 2 | Bad input or usage, such as a wrong argument or a file it cannot read. |
| any | A tool it ran, such as `git`, `gh` or pytest, failed, and this is that tool's own status. It can also be 1 or 2. |

The planner writes its own messages to stderr, and each starts with
`kiln-devops: `. Some start with `::error::` before that, which makes GitHub
show the message on the run's page.

### Where to run them

Run `plan`, `releasable`, `released`, `smoke`, `integration`, `adapters` and
`verify-release` from anywhere inside the repository. They look for the root:
the nearest directory, at or above the current one, whose `pyproject.toml`
declares `[tool.uv.workspace]`. If there is none, the nearest directory with a
`pyproject.toml` is the root, and the repository counts as a workspace of one
member.

Run the others from the repository's root, because they do not look for it.
`requirements` can take another directory as `--root`.

## Checking Python packages

### `plan`

```text
kiln-devops plan [BASE]
```

Compares `HEAD` with `BASE`,
[selects packages](#which-packages-a-change-selects) and prints
[the outputs](#the-plan-outputs) as `$GITHUB_OUTPUT` lines, the `key=value` form
in which a GitHub step hands results to later jobs. They hold every job's matrix
(the list it repeats over) and package list.

### `smoke`

```text
kiln-devops smoke PACKAGE [EXTRA]
```

Tests run against your source, so they pass even when the package you publish
lacks a file or forgets a dependency. `smoke` builds the package and the members
it needs as wheels, the files your users install. It installs them in a clean
environment from what the wheels declare, with no extra (a named set of optional
dependencies) or only the `EXTRA` you name. It then imports the modules in the
package's [smoke table](#what-a-repository-declares), or without one the
package's own module.

### `integration`

```text
kiln-devops integration PACKAGE [--coverage]
```

Starts the package's [declared](#what-a-repository-declares) service containers
with `docker run`, and waits until each passes its health check (`health-cmd`)
or, if it has none, is running. It then runs the package's pytest with the
environment variables from `expose` set, such as the database's address. It
removes the containers, also when pytest fails. `--coverage` writes the run's
coverage data to `.coverage.<package>.integration` at the root.

### `adapters`

An *adapter* is an optional module of a package that comes with an extra of the
same name. For each package that declares `adapters`, this checks that every
name has a module or subpackage under the package's source directory and an
extra of that name, and that none is repeated. It prints one line per problem to
stderr.

### `requirements`

```text
kiln-devops requirements [--root DIR] [--stack {python,node}]
```

If one member required exactly version 1.2.0 of another, everyone who installs
both would be held to that version. So members must depend on each other by
range. `--root` is the current directory by default.

- **`python`**, the default, reads `dependencies` and `optional-dependencies`.
  It wants a lower bound that the member's current version meets, and no exact
  pin.
- **`node`** reads the output of `pnpm ls -r --depth -1 --json` from stdin. It
  wants `workspace:^` or `workspace:~`. It also accepts `workspace:*`, which
  is published as an exact pin, when `nx.json` under `--root` releases all
  packages as one fixed group.

## The release subcommands

CI publishes a version once, and a run that failed halfway must be safe to
repeat. So `release-state`, `release-source` and `release-publish` first ask
GitHub what exists. For them a version has shipped when its GitHub release is
published. A tag alone means that a release failed after tagging, and CI
finishes it.

These subcommands run `git` and `gh`, GitHub's command line tool, in the current
repository. CI reads their stdout, so it carries only what is described here,
and the output of a command that changes something goes to stderr.

### `releasable`

```text
kiln-devops releasable OK_DIR NAME...
```

Prints which of the selected packages (`NAME`) may be released, in release
order. A package may be released when `OK_DIR` holds the marker of each of its
checks, and every selected package it requires may be released too. The others
are named on stderr. They do not make it fail: it exits 0, and CI releases only
the packages it printed.

### `released`

Prints `name dir module version` for each member with a `<name>-v<version>` tag
at `HEAD`. CI publishes the docs of those packages.

### `release-state`

```text
kiln-devops release-state TAG
```

Prints `tag=TAG`, `should-release=`, `draft=` and `tagged=` as `$GITHUB_OUTPUT`
lines, in that order. The last three are `true` or `false`. `should-release` is
`false` once the release is published, and `tagged` says whether `origin` has
the tag.

It reads the release with `gh release view TAG --json isDraft --jq .isDraft`,
where a failure means there is no release, and the tag with
`git ls-remote --tags origin refs/tags/TAG`. For a published release it also
writes `Release TAG already published; nothing to do.` to stderr.

### `release-source`

```text
kiln-devops release-source TAG
```

Prints `sha=<commit>`, the commit to build from (`git rev-parse HEAD`). If
`origin` has the tag, it first checks the tag out, because building an
unfinished release from `HEAD` would ship a different commit under the same
version. It does so with
`git fetch --no-tags origin refs/tags/TAG:refs/tags/TAG` and
`git checkout --detach TAG`.

### `release-publish`

```text
kiln-devops release-publish TAG --title TITLE --target SHA
    [--notes-file FILE] [--upload {pypi,testpypi}] FILE...
```

Publishes the GitHub release for `TAG` with the `FILE`s attached, and prints
nothing. If the release is already published, it writes the same message as
`release-state` to stderr and exits 0. It deletes a leftover draft first
(`gh release delete TAG --yes`). Then it runs one of these:

- when the tag exists:
  `gh release create TAG FILE... --verify-tag --title TITLE --generate-notes`
- otherwise:
  `gh release create TAG FILE... --target SHA --title TITLE --generate-notes`,
  which makes the tag at `SHA`

With `--notes-file FILE`, `--generate-notes` becomes
`--notes-file FILE --latest=false`. CI passes notes for a package of a
workspace, and no single package's release is the latest of the whole
repository. Files ending in `.publish.attestation` are meant for PyPI, so the
release leaves them out.

With `--upload pypi`, it uploads to PyPI before it creates the GitHub release,
so a failed upload publishes no release. If the release is already published, it
uploads nothing. It sends the `*.whl`, `*.tar.gz` and `*.publish.attestation`
files with `uv publish --trusted-publishing always`, except those that
`https://pypi.org/pypi/<name>/<version>/json` already lists. `<name>` and
`<version>` come from `TAG` (`<name>-v<version>`).

With `--upload testpypi`, it does only the upload, to
`https://test.pypi.org/legacy/`, and compares with test.pypi.org. It reads no
release state and runs no `gh` command.

### `verify-release`

```text
kiln-devops verify-release --source {pypi,git} [TAG]
```

Installs a published release into a clean environment and imports its module, as
your users would. Without `TAG` it verifies every package that
[`released`](#released) lists. In a repository with a single package, whose tags
are `v<version>`, pass the tag as `TAG`.

- **`--source pypi`** installs `name==version` with `uv pip install --no-cache`.
  PyPI takes a while to serve a new release, so it tries up to ten times, 30 s
  apart.
- **`--source git`** fetches the tag and installs
  `name @ git+$REPOSITORY_URL@tag`, with the member's directory added if it is
  not the root. You must set the environment variable `REPOSITORY_URL`.

## Versions and changelogs

These read a changelog in the [Keep a Changelog](https://keepachangelog.com)
form, where notes collect under `## [Unreleased]` until a version takes them.
[Versions in the pull request](../architecture/ci.md#versions-in-the-pull-request)
shows how they fit together.

### `notes`

```text
kiln-devops notes CHANGELOG VERSION
```

Prints the body of the `## [VERSION]` section, up to the next `##` heading. The
heading is `## [VERSION]` alone or followed by `- <date>`, and the version must
match exactly. The form `nx release` writes, `## VERSION` with an optional
`(<date>)`, works too. It exits 1 if the heading is missing or its body is
empty.

### `changelog`

```text
kiln-devops changelog CHANGELOG VERSION
```

Moves the body of `## [Unreleased]` under a new `## [VERSION] - <today, UTC>`
heading, below an emptied `## [Unreleased]`. `VERSION` is `x.y.z`, with an
optional `-` or `+` suffix. It exits 1 when there is no `[Unreleased]` heading,
when its body is empty, or when `VERSION` already has a heading.

### `bump`

```text
kiln-devops bump CHANGELOG BUMP [--package NAME]
```

Raises the version with `uv version`, for the member `NAME` when given, then
stamps `CHANGELOG` as `changelog` does. `BUMP` is `patch`, `minor`, `major` or
`x.y.z`. If the `[Unreleased]` section is missing or empty, it exits 1 before it
changes the version, so you never have a version without notes. If there is no
`CHANGELOG` file, it changes only the version.

## Node libraries

CI and `task version` use these in a `node-lib`.

### `docs-only`

```text
kiln-devops docs-only [BASE]
```

Prints `docs-only=true` when every file changed since `BASE` is
[documentation](#which-packages-a-change-selects), judged from the root of the
Nx project the file is in. CI then skips the tests. Otherwise it prints
`docs-only=false`, also when `BASE` is empty or cannot be used.

### `publishable`

```text
kiln-devops publishable [--dirs | --one-version | --ordered]
```

Prints `project version` for each project whose `project.json` is tagged
`publishable`, by project name. You can give one option to print something else:

- `--dirs` prints `project dir`.
- `--one-version` prints the one version all projects share, and exits 1 when
  there is not exactly one.
- `--ordered` prints `name version dir package`, dependencies first, and exits 1
  when the projects depend on each other in a cycle.

### `dist-resolve`

```text
kiln-devops dist-resolve DIST_DIR
```

A `workspace:` range means nothing outside your repository. This rewrites each
one in `DIST_DIR/package.json` from the local package's version, in
`dependencies`, `peerDependencies` and `optionalDependencies`. It also drops the
`workspace-ci` key. It exits 1 when a dependency has no local version or Nx
fails.

### `dist-verify`

```text
kiln-devops dist-verify DIST_DIR
```

Checks that `DIST_DIR/package.json` can be published: no `workspace:` range, a
`name` and a `version`, an entry point (`module` or `exports`), and types
(`typings` or `exports`).

### `site-assemble`

```text
kiln-devops site-assemble [SITE_DIR]
```

Copies what each project's documentation tools built into the site in
`SITE_DIR`, by default `dist/site`:

- the API reference (`compodoc`), from `dist/compodoc/<project>` to
  `SITE_DIR/api/<project>`
- the component examples (`build-storybook`), from `dist/storybook/<project>` to
  `SITE_DIR/storybook/<project>`

It writes `.nojekyll`, and `index.html` unless there is one. It exits 1 when an
output is missing or Nx fails.

## The consumer matrix

```text
kiln-devops consumer PROJECT_ROOT [--cell NAME]
```

A library can pass its own tests and still fail for the person who installs it,
because a file is missing or their version of a framework does not work with it.
So this installs the packed library once for each combination of packages you
declare, called a *cell*.

`PROJECT_ROOT` is the library's directory, such as `libs/ng-tailwind`. For each
cell, or only the one named by `--cell`, it installs the tarball
`dist/tarballs/<name>-<version>.tgz` into a fresh project under
`dist/consumer-fixtures/`. There it imports the `preload` modules, then every
JavaScript entry point in the library's `exports`, and then runs your `hook`.

You declare the cells under `workspace-ci.consumer` in the library's
`package.json`:

| Key | Type | Meaning |
| -- | -- | -- |
| `cells` | table | Required, at least one. Each key is a cell name matching `[A-Za-z0-9._-]+` and each value a table with optional `dependencies` and `preload`. |
| `cells.<name>.dependencies` | table of strings | Packages installed beside the tarball in that cell. |
| `cells.<name>.preload` | list of strings | Modules imported before the entry points, in order, after the top-level ones. |
| `dependencies` | table of strings | Merged into every cell. The cell's own value wins. |
| `preload` | list of strings | Imported in every cell. |
| `hook` | string | Optional path to a `.mjs` file from the workspace root, run in each cell as `node hook.mjs <fixture> <cell>` after the imports. `<fixture>` is the cell's project directory. |

This cell tests the library with Angular 21 and with the workspace's own build
of another library:

```json
{
  "workspace-ci": {
    "consumer": {
      "cells": {
        "angular-21": {
          "dependencies": { "@angular/core": "21.0.0", "@rn-forge/ng": "workspace:*" },
          "preload": ["@angular/compiler"]
        }
      }
    }
  }
}
```

The value `"workspace:*"`, in a cell or at the top level, means the tarball of
that library at its current version, installed as
`file:<root>/dist/tarballs/<member tarball for its current version>`. The key
must be the name of a workspace member: an Nx project whose `package.json` has a
name and a version. Any other value is installed as written.

A cell that fails does not stop the others. It exits 1 when a cell or an Nx
command failed, and 2 for bad input, such as an unknown `--cell`, a
`workspace:*` key that is no member or a missing tarball. It looks for the
tarballs before it installs anything, and names the expected path and the
command that makes it: `Run "nx run <dir>:pack" first.`

## Licences and Sonar

### `licenses`

```text
kiln-devops licenses --format {pip-licenses,pnpm}
    [--deny PATTERN]... [--ignore PACKAGE]...
```

Reads the JSON of the tool named by `--format` from stdin. It prints
`name version licence` to stderr for each package whose licence matches a denied
pattern. `--deny` replaces the default list: `GPL`, `GPL-*`, `AGPL`, `AGPL-*`
and `UNKNOWN`. `--ignore` names a package that is never reported.

### `sonar-target`

Prints the `branch-arg=` line for CI's Sonar scan, from the environment
variables `EVENT_NAME`, `REF_TYPE` and `REF_NAME`.

### `sonar-local`

```text
kiln-devops sonar-local [--dry-run] [--branch NAME]
```

Runs `task test:coverage`, then `sonar-scanner` with the checked-out branch and
`-Dsonar.qualitygate.wait=true`. It stops if the tests fail. You need
`SONAR_TOKEN` set and `sonar-scanner` on your `PATH`. It refuses to scan `main`.
`--branch` names the branch when none is checked out. `--dry-run` prints the
branch and both commands, and runs neither.

## Skipping tests that have passed

### `tested`

```text
kiln-devops tested key|suites|store [FINGERPRINT] [--quick]
```

`task validate` uses it to run the tests only on code they have not passed on. A
*fingerprint* is a hash of every file that git does not ignore and that is not
[documentation](#which-packages-a-change-selects), with the versions of Python
and Node. Run it from the repository root.

- `key` prints `passed` when every test has passed on this fingerprint, and
  otherwise the fingerprint. It prints nothing when `CI` or `PYTEST_ADDOPTS`
  is set and not empty, or when there is no fingerprint, as outside a git
  repository. Then every test runs and nothing is remembered.
- `suites` says that the tests were skipped, then runs each suite in
  `[tool.workspace-ci.suites]` with `uv run pytest`. It returns the first
  status that is not 0. With `--quick`, as `task validate:quick` runs it, each
  suite also leaves out the tests marked `slow`, and a suite with no test left
  counts as passed.
- `store FINGERPRINT` remembers the pass, unless the code has changed since
  `key` printed the fingerprint. It keeps one empty file per fingerprint in
  the git folder, which all worktrees share.

### `quick-filter`

```text
kiln-devops quick-filter [DIR]
```

`task validate:quick` uses it to leave out the pytest tests marked `slow`. It
prints the expression for pytest's `-m` option, for the tests in `DIR`, or in
the current folder. `DIR` has to be inside the current folder.

pytest obeys only the last `-m`, so `-m "not slow"` alone would bring back the
tests that your own `addopts` leaves out. The command therefore reads the `-m`
in `addopts` and keeps it. With `addopts = "-m 'not scaffold'"` it prints:

```text
(not scaffold) and not slow
```

Without a `-m` in `addopts`, it prints `not slow`.

## Upgrading a locked package

### `upgrade-package`

`upgrade-package PACKAGE`, which `task deps:upgrade -- <package>` runs, moves
one package in `uv.lock` and `pnpm-lock.yaml`, in each of them that holds it.
`uv` and `pnpm` both succeed and change nothing when you mistype a name, so the
command first refuses a name that no lock file holds. Your repository's own
packages count as not held.

It runs `uv lock --upgrade-package` or
`pnpm update --recursive --no-save --lockfile-only --depth Infinity`, so no
`pyproject.toml` or `package.json` changes. It then prints each package that
moved, with its old and new version, and runs `task sync`. A package that no
newer version is allowed for is not a failure. If a command fails or you
interrupt it, the lock files are put back.

## Release pages and security evidence

A repository can plan its work in numbered releases, each with a page in
`docs/releases/`. When release 8 is out, you set the status on its page to
`shipped`. This is separate from the versions of your packages. The tasks for
these subcommands exist only when you turn on `umbrella-release` or
`release-evidence`, which are off by default
([`[ci.checks]`](../architecture/ci.md#cichecks)).

### `umbrella`

```text
kiln-devops umbrella --sha SHA [--releases DIR] [--dry-run] [--evidence]
```

An *umbrella* release is the GitHub release for a whole numbered release, tagged
`release-<n>`, beside those of the packages. This creates it, at `SHA`, for the
newest page marked `shipped`, unless it exists. `DIR` is `docs/releases` by
default. An older shipped page without a GitHub release is only named on stderr,
because this commit is not the one that shipped it.

`--dry-run` prints the `gh` command instead of running it. `--evidence` attaches
the release's `security.md` and its run's `security-evidence.json`, or says why
not and creates the release without them. A missing `DIR` exits 2.

### `evidence collect`

```text
kiln-devops evidence collect --run ID --sha SHA --controls FILE
    [--attempt N] [--out FILE]
```

Records what each security *control*, such as the dependency audit, found in one
CI run. It reads the list of controls from `FILE`, which kiln generates, and the
run's jobs, tags and releases through the GitHub API. It writes the record to
`--out`, by default `security-evidence.json`, and prints it as a table. It only
reports, so a failed control does not change the exit status. If it cannot read
the repository, the jobs or the tags, it exits 2.

### `evidence render`

```text
kiln-devops evidence render --run ID --release N [--releases DIR]
```

Downloads the run's `security-evidence` artifact and writes it as `security.md`
in the folder of release `N` under `DIR` (`docs/releases` by default). CI cannot
see whether GitHub's push protection is on, so it records that control as
`not checked`. This subcommand runs with your own access and fills it in when it
can read the setting. It prints the page's path to stderr. A missing release
page or artifact exits 2.

## What it discovers

You do not list your packages for the planner. It reads the manifests you
already have, so the plan cannot fall behind them.

- **Packages** are the members of the root `[tool.uv.workspace]`, without those
  in `exclude`. The planner assumes no name prefix.
- **Internal requirements** are the members named in a package's dependencies,
  optional dependencies and dependency groups. Dependency groups are not
  published, so release order and `releasable` ignore them. A cycle among the
  rest is an error.
- **The import name** is `[tool.uv.build-backend].module-name`. Without it, it
  is the one package under `src/`, or else the project's name with `_` for
  `-`. `verify-release` imports it, and so does `smoke` by default.

### Which packages a change selects

A changed file selects the member it is in, and every member that depends on
that one. Two cases differ:

- A change only to documentation selects no package. That means `docs/`,
  `mkdocs.yml` and top-level Markdown, at the root or in a member's directory.
- Any other change outside the members, such as one to the root
  `pyproject.toml`, selects every package.

`BASE` must be a branch, a tag, a commit SHA or a form such as `HEAD~1`, and an
ancestor of `HEAD`. Otherwise, or if it is empty, the planner cannot know what
changed and selects every package.

## What a repository declares

What the manifests do not say, you add in `[tool.workspace-ci]` tables. All of
them are optional. "Root" is the `pyproject.toml` at the repository's root, and
"package" is the member's own.

| Table | Where | Holds |
| -- | -- | -- |
| `[tool.workspace-ci]` | root | `pytest-args`: arguments for every package's test run. |
| `[tool.workspace-ci.suites]` | root | One pytest run over the whole workspace per key. The key names it, the value is its list of pytest arguments, and each is its own job. |
| `[tool.workspace-ci.integration.<service>]` | package | One service container the package's tests need. Only `image` is required. |
| `[tool.workspace-ci.smoke]` | package | `modules`, imported in every smoke run; `setup`, a script run before the imports; and `extras`, one smoke job per extra with the modules it adds. |
| `[tool.workspace-ci]` | package | `adapters`: the names of the package's [adapter modules](#adapters). |

[Integration: services as data](../architecture/ci.md#integration-services-as-data)
has an example of a service and all its keys. The planner refuses the older
`[tool.workspace-ci.postgres]` and `[tool.workspace-ci.redis]` tables, and names
the `integration` table that replaces each. A package without a smoke table
still gets one smoke job, with no extra.

## The `plan` outputs

The generated workflow starts its jobs from these lines, so they are a contract
between the planner and the workflow. Removing or renaming a key, or changing
what a row holds, is a breaking change and takes a major version bump. A new key
or a new row field is a minor change.

A string is written as it is, and a list or a boolean as JSON. In the last
column, "Selected" means that only the selected packages are in the list. "Every
suite" and "Workspace" are the same whatever the change.

<!-- plan-outputs:start -->

| Key | Value | Scope |
| -- | -- | -- |
| `release-order` | List of package names. | Selected |
| `packages` | List of rows `{name, dir}`. | Selected |
| `integration` | List of rows `{name, dir, services, marker}`, one per package that declares a service. `services` is the list of service names. | Selected |
| `smoke` | List of rows `{name, extra, marker}`, one per smoke check. `extra` is empty for the run with no extra. | Selected |
| `suites` | List of rows `{name, args}`, one per `[tool.workspace-ci.suites]` key. `args` is a shell-quoted string. | Every suite |
| `pytest-args` | Shell-quoted string of the root `pytest-args`, empty if there are none. | Workspace |
| `docs` | `true` if `mkdocs.yml` exists at the root, else `false`. | Workspace |

<!-- plan-outputs:end -->

`docs` says only that the file exists, not that the change touched the docs.
