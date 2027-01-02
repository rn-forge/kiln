# CI

Every repository kiln makes needs CI: something that checks a change before you
merge it, and publishes a new version afterwards. If each repository had its own
set of workflows, you would have to relearn CI in every one, and a fix to one
would not reach the others. Branch protection, GitHub's rule about what must
pass before a merge, would need a list of job names that changes as packages
come and go.

So kiln writes one workflow, `.github/workflows/ci.yml`, for every repository.
It runs the same *stages*, such as testing, scanning and publishing, in the same
order, and you require one check, `ci-ok`. What differs between *archetypes*
(kinds of repository, such as `python-lib`) is the work each `task` command
does, and a stage that an archetype has no use for is left out.

The decision is [ADR-0016](../adr/ADR-0016.md), and the rules CI must meet are
in [the standard, section 8](../reference/standard-repo.md#8-ci-shape).

## One change, from pull request to release

The example is a Python repository with the default settings. A Node library and
a docs site run fewer stages, as
[their sections](#what-differs-between-repositories) say.

```mermaid
flowchart TD
    start(["Pull request, or push to main"]) --> validate["validate<br/>lint, types, docs build"]
    start --> secret["secret-scan"]
    validate --> review["dependency-review<br/>pull requests only"]
    validate --> plan["plan<br/>which packages to test"]
    plan --> test["test"]
    plan --> integration["integration"]
    plan --> smoke["smoke"]
    plan --> suites["suites"]
    test --> sonar["sonar<br/>coverage and quality gate"]
    integration --> sonar
    smoke --> sonar
    suites --> sonar
    sonar --> checks{{"checks-ok<br/>did every check pass?"}}
    secret --> checks
    review --> checks
    checks --> release
    subgraph publish["Only on a push to main"]
        release["release"] --> verify["verify-release<br/>install what was published"]
        verify --> docs["docs<br/>deploy to GitHub Pages"]
    end
    checks --> ok{{"ci-ok<br/>the one required check"}}
    docs --> ok
```

### You open a pull request

1. `validate` checks the repository as a whole: formatting, lint, types, kiln's
   own rules and the docs build. The jobs that test your code wait for it, so
   a broken file stops the run before they start. `secret-scan` starts beside
   it and searches the git history for leaked secrets.
1. `dependency-review` fails if you added a dependency with a known
   vulnerability.
1. `plan` compares your branch with its base and selects the packages you
   changed, and those that depend on them.
1. Four jobs run side by side. `test` runs the tests of each selected package.
   `integration` runs them again against real services, such as a database,
   where a package declares any. `smoke` installs the built package and
   imports it. `suites` runs the tests you declare for the whole repository.
1. `sonar` combines the coverage those jobs measured, sends it to SonarQube
   Cloud and waits for the quality gate, its pass or fail.
1. `checks-ok` fails if any job before it failed or was cancelled. The three
   publishing jobs are skipped, because this is not a push to `main`, and
   `ci-ok` passes. You can merge.

If you push again, GitHub cancels the run in progress and starts over.

### You merge it

The merge is a push to `main`, and the same checks run on the merged code. This
time `plan` compares with the last push whose run was green. Then:

1. `release` looks at the version. If that version already has a release, there
   is nothing to publish. If it has none, because you raised it or this is the
   first merge, it builds the package, signs a statement of where it was
   built, and publishes a GitHub release with its tag.
1. `verify-release` installs what was published into a clean environment outside
   the repository, as your users would, and imports it.
1. `docs` deploys the docs site, whether or not there was a release.
1. `ci-ok` reports on all of it.

A later push to `main` waits for the running one, so a release is never cut off
midway.

## How it works

### One workflow and one required check

kiln owns `ci.yml`, so you never edit it. You extend it through
[`config.toml`](#hooks). Require only `ci-ok` in branch protection. It counts a
skipped job as passed, so the other jobs can be skipped, renamed or multiplied
without a change to branch protection.

CI runs on a pull request into `main`, on a push to `main`, and when you start
it by hand on any branch (a *dispatch*, `workflow_dispatch`). A push to another
branch runs nothing unless a pull request into `main` is open for it.

### Every check is a `task` command

A step in the workflow runs a `task`, never `uv`, `pytest` or another wrapped
tool. The only exception is two Nx Cloud commands in a [`node-lib`](#node-lib).
You can therefore run most failed checks on your laptop, such as `task lint` or
`task test`. Some `ci:*` tasks work only in CI, because they need the event, a
token or a file from another job.

A check gets a job of its own only when it needs one: for the full git history,
extra permissions, services, a schedule, or a guard that skips pull requests
from forks. The rest are part of `task validate` or `task lint`.

### The pinned kiln

If CI ran whatever kiln was newest, one bad kiln release could break many
repositories at once. So CI runs the kiln your repository names as `[kiln] ref`
in `.rn-forge/kiln/config.toml`, its *pin*. A new kiln release does nothing
until you move the pin, and a bad one then fails only the pull request that
moves it.

`uvx`, which runs a program without adding it to your project, fetches that kiln
into an environment of its own. This works without any Python code in the
repository. kiln stays out of the repository's lock file, because a shared lock
would force the two to agree on every dependency.

CI runs the committed workflows and `task` commands with locked dependencies,
and never applies a change to a generated file ([ADR-0006](../adr/ADR-0006.md)).
It trusts the committed `state.json` (the record of what kiln last wrote),
`config.toml` and `standard.md` (the rules for your repository) without deriving
them again. The code of kiln's checks is not committed. It comes with the pin.

By default `kiln doctor --full`, which renders every file again and compares,
runs in `validate` on every run. With `[ci] doctor_full = "default-branch"` it
runs only on a push to the default branch and on a dispatch.

### The Python version

If CI chose its own Python, a test could fail there and pass on your machine. So
CI runs on the version in `.python-version`, the file `uv` reads on your
machine, and your tests run on the same Python in both places.

To move to another version, change the file and run `task sync`, which may also
change `uv.lock`. Commit both and push. You can take a newer Python before kiln
itself does. The oldest version kiln supports is the one it writes into a new
repository, 3.14 now. `kiln apply` raises an older version to that minimum and
writes a missing file, and never touches a newer one; after an apply that raises
it, run `task sync`.

`requires-python` in `pyproject.toml` is separate. It says what people who
install your package may run, so changing `.python-version` leaves it alone.

### The planner

CI has to decide things, such as which packages a change affects. As shell
inside a workflow, that logic would be hard to test, and each fix would change a
generated file in every repository. So anything more than calling a task lives
in the *planner*, the `kiln-devops` program (`rn_forge.kiln.devops`), which the
workflow reaches through `task ci:*` ([ADR-0017](../adr/ADR-0017.md)).

The planner ships in kiln's *wheel*, the file Python installs a package from,
and comes from the same pin, so the workflow and the planner it calls change and
release together, and a planner fix changes no generated file. The tasks run it
with `uvx`, except in kiln's own repository, which uses `uv run`. It never runs
in your product. Its core knows neither the CI platform nor the language, and
separate parts handle uv workspaces and GitHub Actions.
[Its reference](../reference/kiln-devops.md) lists the subcommands.

### The pre-release barrier

A release should wait for every check. If `release` listed the checks itself, a
forgotten one would not stop it. GitHub's default condition does not help: a job
normally runs only if all the jobs it needs succeeded, so one test job that was
rightly skipped would skip the release too.

`checks-ok` solves both. It always runs, and it fails only if a job it needs
failed or was cancelled. `ci-ok` works the same way. Its list is written once,
in a kiln template, and holds every job that comes before a release, including
the [jobs you declare as required](#cijobs-and-required).

| Job | Waits for | Runs |
| -- | -- | -- |
| `release` | `checks-ok`, and `plan` in Python | on a push to `main` |
| `verify-release` | `release` | after a successful `release` |
| `docs` | `checks-ok`, `release`, `verify-release` | on a push to `main` |
| `ci-ok` | `checks-ok` and every job after it | always |

- `release` runs only if `checks-ok` succeeded, so a failed check of any kind
  blocks publishing, and not only the merge.
- `verify-release` installs from where the release went, which follows the
  *release mode*, `[ci] release`. With `tag-exists`, the default for Python,
  that is the git tag. With `pypi` it is PyPI. With `nx-dispatch`, the default
  for a `node-lib`, or `npm`, it is the packed libraries on the GitHub
  release. The job is skipped when `release` published nothing, except in a
  `python-lib`, where it follows every successful `release` and checks each
  tag made at the commit.
- If `verify-release` fails, the release is already public and stays so. `docs`
  does not deploy, and `ci-ok` fails. Fix the problem and release a new
  version. Never delete or move the published tag
  ([the runbook](../runbooks/releasing.md#if-a-release-fails)).
- `docs` still deploys when the release jobs were skipped, but not if one of
  them failed or was cancelled. If you turn Sonar or releases off, it still
  waits for the remaining checks.

## The stages

The stages run from top to bottom, except that those from `test` to `suites` run
side by side. The table shows the command each one calls. "One package" stands
for `python-tool`, `python-app`, `python-web-api` and `python-web-app`. A
`docs-site` has only two of these stages: `validate` (`task ci:validate`) and
`docs` (`task docs:build`).

| Stage | `python-lib` | One package | `node-lib` |
| -- | -- | -- | -- |
| `validate` | `task lint`, `task ci:adapters`, `task docs:build` | `task ci:validate` | `task ci:validate` |
| `plan` | `task ci:plan` | `task ci:plan` | none |
| `test` | `task ci:test` | `task ci:test` | `task ci:test` |
| `test-frontend` | none | `task ci:test:frontend`, in `python-web-app` only | none |
| `integration` | `task ci:integration` | `task ci:integration` | none |
| `smoke` | `task ci:smoke` | `task ci:smoke` | `task ci:smoke` |
| `suites` | `task ci:suites` | `task ci:suites` | none |
| `sonar` | `task ci:sonar:target`, `task ci:sonar:coverage` | the same | `task ci:sonar:test`, `task ci:sonar:reports` |
| `release` | `task ci:release:build`, `task ci:release:publish` | `task ci:release:state`, `task build`, `task ci:release:publish` | `task ci:release:*` |
| `verify-release` | `task ci:verify-release` | `task ci:verify-release` | `task ci:verify-release` |
| `docs` | `task ci:docs:publish` | `task docs:build` | `task docs:build`, `task ci:docs:site` |

`secret-scan` runs `task ci:secret-scan`. `dependency-review` is a pinned action
with no task.

### When a job is skipped

- **`dependency-review`** runs on pull requests only.
- **`secret-scan`** is skipped for a pull request from a fork. It is on by
  default, and `[ci.checks] secret-scan` turns it off.
- **`sonar`** is skipped for a pull request from a fork or from Dependabot,
  which cannot see the token, and for a dispatch on a branch other than
  `main`, for which SonarQube Cloud's free plan keeps no readable result. It
  is also skipped when a job it waits on failed or was cancelled, because that
  job's coverage is missing.
- **A change only to documentation** skips `test`, `test-frontend`,
  `integration`, `smoke` and `sonar`. Documentation means `docs/`,
  `mkdocs.yml` and top-level Markdown, at the root or in a package's own
  folder. `validate`, `dependency-review`, `secret-scan` and `suites` still
  run, and `ci-ok` passes.
- **`release`, `verify-release` and `docs`** run only after a merge, apart from
  a [TestPyPI trial](#how-a-release-is-decided). `[ci] release = "none"`
  removes the first two.

## Versions in the pull request

You choose the version in a pull request, never at release time
([ADR-0016](../adr/ADR-0016.md)). Python and Node do it the same way.
[Releasing](../runbooks/releasing.md#cutting-a-release) has every step around
it; this is the part that concerns the version:

1. As work closes, write the release notes under `## [Unreleased]` in
   `CHANGELOG.md`.
1. In a pull request, run `task version -- <patch|minor|major|x.y.z>`. Add the
   package's name in a `python-lib`, or the project's in a `node-lib` with
   independent releases. The command stops if no notes are written. Otherwise
   it raises the version, moves the notes under `## [x.y.z] - YYYY-MM-DD` and
   formats the file. It makes no commit and no tag.
1. Commit the result and merge.

`release` uses that section as the notes of the GitHub release
(`kiln-devops notes`). In a Python repository with one package, GitHub generates
the notes instead. The command runs `kiln-devops bump` in Python, and
`nx release version` with `kiln-devops changelog` in Node.

## What differs between repositories

### Python archetypes

Every Python archetype runs the flow in the diagram. `python-lib` plans a
workspace, a repository of many packages, called *members*. The others count as
a workspace of one member, so `plan` selects that member or nothing. In
`python-web-api` and `python-web-app` the member is the API package, in the
folder that `api_dir` under `[archetype]` names.

- **`validate`** with one package runs `task lint`, `task typecheck` and
  `task docs:build`. For `python-web-app` that includes the frontend's lint
  and its type check, which is the Angular build.
- **`test`** with one package runs its pytest suite. In a `python-web-app` that
  is the API's suite.
- **`test-frontend`**, in a `python-web-app`, runs the frontend's own tests with
  `task ci:test:frontend`, which calls `node:test`. It runs once, whenever
  `plan` selects any package, so a change to the API alone runs it too. So
  does a change to the frontend alone: a change outside every package selects
  them all, the API package included, unless it is only to documentation. With
  Sonar on, the job hands the frontend's coverage to `sonar`. If you override
  `node:test`, CI runs your command, and the job passes even if the command
  writes no coverage report.
- **`sonar`** gets its coverage from the `test`, `integration` and `suites`
  jobs, and in a `python-web-app` from `test-frontend`. It runs only the tests
  of the packages `plan` did not select. If you override `python:test` or
  `python:test:coverage`, kiln cannot know what your command measures, so
  `sonar` runs `task test:coverage` instead. In a repository with one package,
  that override also changes the `test` job, which then runs `task test`, and
  `test-frontend` hands over no coverage, because `task test:coverage` runs
  the frontend's tests itself.
- **`release`** with one package asks `task ci:release:state` whether the
  version is new, on every push to `main`.

### Integration: services as data

Some tests need a real database or another service. If kiln knew each kind of
service, every new one would need a change in kiln. So a package declares the
containers its tests need in its own `pyproject.toml`, and nothing in kiln names
a database.

```toml
[tool.workspace-ci.integration.postgres]
image = "postgres:17"
ports = ["5432:5432"]
health-cmd = "pg_isready -U ci"
health-wait = 120

[tool.workspace-ci.integration.postgres.env]
POSTGRES_USER = "ci"
POSTGRES_PASSWORD = "ci"
POSTGRES_DB = "ci"

[tool.workspace-ci.integration.postgres.expose]
DATABASE_URL = "postgresql://ci:ci@localhost:5432/ci"
```

For each selected package that declares a service, `task ci:integration` starts
the containers, waits until they are healthy, runs the package's tests with the
`expose` variables set, and removes the containers.

| Key | Holds |
| -- | -- |
| `image` | the container image; required |
| `command` | arguments added after the image |
| `ports` | `host:container`, passed to `-p` |
| `volumes` | `src:dst[:ro]` |
| `health-cmd` | the container's health command |
| `health-wait` | seconds to wait for health |
| `env` | variables set in the container |
| `expose` | variables set for the tests |
| `pytest-args` | extra pytest arguments for this run |

The `src` of a volume is relative to the package directory, and kiln makes it
absolute. `health-wait` is 120 by default and at least 1. kiln checks every two
seconds, so it sets both `--health-retries` and its own number of checks to
`ceil(health-wait / 2)`. The `pytest-args` here come after the root
`pytest-args`.

### Library workspaces

A `python-lib` holds packages that are published one by one. Released in the
wrong order, one could require a version that does not exist yet. So this
archetype tests what changed, releases in dependency order, and installs each
release from outside the repository ([ADR-0014](../adr/ADR-0014.md)).

- **A member may depend on another member,** even one that is not on kiln's list
  of allowed rn-forge packages. What counts is that it is in this workspace,
  not its name. The requirement must still be a version range or a URL,
  because whoever installs the wheel has no workspace to find it in. If it
  names a sibling's tag, that sibling is released first.
- **`sonar-project.properties`** lists the sources and tests of the configured
  packages, so CI passes neither.
- **Import contracts**, the rules about which code may import which, may be your
  own, with
  [`import_contracts = "own"`](../reference/standard-repo.md#4-the-import-boundary).
- **The `ci:*` tasks** are public only because a workflow has to run them.

### `python-lib`, event by event

#### What the plan selects

| Event | Compared with | Selected |
| -- | -- | -- |
| Pull request | its base commit | changed packages and their dependents |
| Push to `main` | the last green push | the same |
| Dispatch | nothing | every package |

The last green push is the head of the last `ci.yml` push run on `main` that
passed. A package that failed therefore stays selected until it passes, even if
the next push does not touch it.

- A file in a member's folder selects that member, then its dependents.
- A change outside every member selects every package, unless it is
  [documentation](#when-a-job-is-skipped). Examples are the root
  `pyproject.toml`, `uv.lock` and `.github/`.
- If there is no commit to compare with, or it is not an ancestor of `HEAD`,
  every package is selected. That happens on a dispatch, on the first run
  after you adopt kiln, and after a force-push.

With two or more members, the `plan` job first checks that members depend on
each other by range (`task ci:internal-ranges`).

#### What each job does

`test`, `integration` and `smoke` run once for each selected package. The other
jobs run on the repository as a whole.

- **`validate`** runs `task lint`, whose checks are in
  [the standard, section 5](../reference/standard-repo.md#5-what-task-validate-proves).
  It then checks each package's declared *adapters* (`task ci:adapters`). An
  adapter is an optional module that comes with an *extra*, a named set of
  optional dependencies. Last, it builds the root site and every package site
  strictly.
- **`test`** runs ruff, pyright and pytest for one member.
- **`integration`** runs only for a member that declares a
  [service](#integration-services-as-data).
- **`smoke`** builds the wheel, installs it into a clean environment and imports
  it. It runs with no extra, then with each declared extra alone, so one extra
  cannot hide what another forgot.
- **`suites`** runs every pytest suite in the root `[tool.workspace-ci.suites]`,
  whatever was selected.
- **`release`** builds each package with its SBOM, the list of what it contains
  (`task ci:release:build`), attests them, which signs a statement of where
  they were built, then publishes (`task ci:release:publish`) under the tag
  `<package>-v<version>`. It is skipped when nothing was selected.
- **`docs`** deploys the versioned site of each package tagged at this commit
  with `mike`, then the root site with `packages/` inside it. It needs a root
  `mkdocs.yml`.

#### How a release is decided

If you did not raise a package's version, CI tests it again and publishes
nothing.

- **Any failed check holds back every package.** One package's failure stops the
  whole run's releases.
- **Each package also needs its markers.** A marker is a small file,
  `ok-<marker>`, that every passing `test`, `integration` and `smoke` job
  uploads. `release` publishes a package only when all its markers exist and
  every selected package it requires can be released too. That guards against
  a check that was skipped.
- **The release is the record, not the tag.** CI skips a version whose release
  is published. It rebuilds an unfinished one from its tag, if it has one, and
  replaces the draft.
- **The notes** are the package's changelog section. A package's release is
  never marked "Latest", GitHub's label for one release of a repository,
  because no single package's release is the latest of them all.

With `[ci] release = "pypi"`, CI uploads the wheel and the sdist (the source
archive) to PyPI, each with an attestation in PyPI's format (PEP 740), before it
creates the GitHub release. A rerun uploads only the files PyPI lacks.

A dispatch with `testpypi` set is the one way to run `release` without a push to
`main`. It builds every package that can be released from `HEAD`, uploads them
to TestPyPI, and creates no tag and no release. Everywhere else, `smoke` is the
proof that the packages install.

### `node-lib`

A `node-lib` is a repository of published JavaScript libraries, built with Nx.
Nx already knows which projects a change affects, so there is no `plan` job
([ADR-0015](../adr/ADR-0015.md)). Every step is a `task` over Nx, and the
helpers that assemble the docs site, write release notes and check the packed
libraries are `kiln-devops` subcommands.

```text
validate > test-cloud or test-local > smoke > sonar > checks-ok
checks-ok > release > verify-release > docs > ci-ok
```

- **`validate`** runs `task ci:validate`, the checks that Nx does not run, among
  them Prettier's layout check, the dependency audit and, when it is on, the
  licence check. It also finds out whether the change is
  [only to documentation](#when-a-job-is-skipped).
- **`test-cloud` or `test-local`** runs `task ci:test`: Nx's lint, test, build
  and end-to-end tests on the affected projects. A dispatch, or a change
  outside every project and the docs, runs all projects. `test-local` runs on
  GitHub's machine. `test-cloud` runs on Nx Cloud's when the repository
  variable `USE_NX_CLOUD` is `true` or, on a dispatch, when you check
  `use-nx-cloud`. The other job is always skipped.
- **`smoke`** packs the publishable libraries and checks the packages, once a
  test job has succeeded.
- **`sonar`** reuses the coverage of `test-local` and tests only the projects
  without a report. After `test-cloud` there is no report, so it tests them
  all. If you override `node:test`, it runs `task test:coverage` instead.
- **`docs`** builds the MkDocs site, then adds the API reference and the
  component examples (`task ci:docs:site`).

Two commands are not tasks. The setup action calls `nx start-ci-run` for
`test-cloud` before anything is installed, when no task could find `nx` yet, and
`test-cloud` ends with `nx fix-ci`, which asks Nx Cloud to suggest fixes for
what failed.

#### How `node-lib` releases

All publishable libraries release together as `v<version>`. With
`release_group = "independent"`, each project has its own version and a
`<project>-v<version>` tag. What `release` does depends on the tag:

| Tag and release | What `release` does |
| -- | -- |
| no tag | makes a new release |
| a tag, with a draft or no release | resumes |
| a tag with a published release | nothing |

A new release tags `HEAD`, builds and verifies the packages, attests them and
pushes only the tag. It then creates the GitHub release as a draft, publishes to
npm (with `release = "npm"`), publishes the draft, and moves the rolling
`latest` release. Independent releases have no `latest`. The draft is published
only after npm succeeded, so a published release is a finished one. `latest` is
a release that always holds the newest packages, so its download address never
changes.

`release` works out the rest from the version. The npm tag is `latest` for
`x.y.z`, and the prerelease name, the `<id>`, for `x.y.z-<id>.<n>`. It is the
repository's first release if no other `v*` tag exists. There is no dry run to
choose, because `smoke` already packs the libraries on a pull request that
changes code.

A resumed release publishes again, and `nx release publish` skips any version
npm already has. It works only from the commit the tag is on, and fails from any
other. CI never commits.

### `docs-site`

A `docs-site` has no code to plan, test, scan or release. Between `validate` and
`docs` it runs only `dependency-review`, `secret-scan` and `checks-ok`.

## Checks by archetype

A *check* is one thing CI looks at, such as the linter or the secret scan. The
last column says how each is turned on:

- **S, standard:** always on.
- **D, derived:** on when the repository calls for it, with no key.
- **C, configured:** a key in `config.toml`, on by default unless the table says
  otherwise.

A blank cell means the archetype does not run the check. In the `lib` column,
"test" means that the `test` job runs it for each package, and not `validate`.

<!-- BEGIN derived ci-matrix -->

| Check | Verb | lib | tool | app | web-api | web-app | node-lib | docs-site | Switch and key |
| -- | -- | -- | -- | -- | -- | -- | -- | -- | -- |
| ruff check and format | `task lint` | yes | yes | yes | yes | yes |  |  | S |
| pyright strict | `task typecheck` | test | yes | yes | yes | yes |  |  | S |
| `lint-imports` | `task lint` | yes | yes | yes | yes | yes |  |  | S |
| Markdown, TOML and YAML formatting | `task lint` | yes | yes | yes | yes | yes | yes | yes | S |
| `kiln doctor` | `task lint` | yes | yes | yes | yes | yes | yes | yes | S; `--full` per `[ci] doctor_full`, default `every-run` |
| zizmor, actionlint | `task lint` | yes | yes | yes | yes | yes | yes | yes | S |
| `pip-audit` | `task lint` | yes | yes | yes | yes | yes |  |  | S; ignore list `[ci.checks] pip-audit` |
| `pnpm-audit` | `task node:lint:audit` |  |  |  |  | yes | yes |  | S |
| Nx lint, test, build | `task node:*`, `task ci:test` |  |  |  |  | yes | yes |  | S |
| pytest | `task test` | test | yes | yes | yes | yes |  |  | S |
| Services, smoke, suites | `task ci:*` | yes | yes | yes | yes | yes |  |  | D: a package declares them |
| Adapters check | `task ci:adapters` | yes |  |  |  |  |  |  | S |
| Docs strict build | `task docs:build` | yes | yes | yes | yes | yes | yes | yes | D: every repository |
| `dependency-review` | action | yes | yes | yes | yes | yes | yes | yes | S |
| Sonar | `sonar` job | yes | yes | yes | yes | yes | yes |  | C: `[ci] sonar`, default `true` |
| Release | `release` job | yes | yes | yes | yes | yes | yes |  | C: `[ci] release`, default `tag-exists`; `pypi` for `python-lib`; `nx-dispatch` or `npm` for `node-lib`; `none` |
| `verify-release` | `task ci:verify-release` | yes | yes | yes | yes | yes | yes |  | D: a release mode other than `none` |
| Docs deploy | `docs` job | yes | yes | yes | yes | yes | yes | yes | D: every repository |
| Package tarballs | `task ci:smoke` |  |  |  |  |  | yes |  | S |
| `ci-ok` | none | yes | yes | yes | yes | yes | yes | yes | S |
| `licenses` | `task python:lint:licenses`; `node-lib`: `task node:lint:licenses` | yes | yes | yes | yes | yes | yes |  | C: `[ci.checks] licenses`, default `true`; a table sets `deny` and `ignore` |
| `secret-scan` | `task ci:secret-scan` | yes | yes | yes | yes | yes | yes | yes | C: `[ci.checks] secret-scan`, default `true` |
| `internal-ranges` | `task ci:internal-ranges` | yes |  |  |  |  | yes |  | S in a `node-lib`; D in a `python-lib`: two or more members |
| `umbrella-release` | `task ci:release:umbrella` | yes | yes | yes | yes | yes | yes |  | C: `[ci.checks] umbrella-release`, default `false` |
| `release-evidence` | `task ci:release:evidence` | yes | yes | yes | yes | yes | yes |  | C: `[ci.checks] release-evidence`, default `false` |
| `scorecard` | none | yes | yes | yes | yes | yes | yes | yes | C: `[ci.checks] scorecard`, default `false`; public repositories only |

<!-- END derived ci-matrix -->

The same table, cut to your archetype, is under "CI checks" in
`.rn-forge/kiln/standard.md`.

## Hooks

Your repository may need something kiln cannot know about, such as a tool
installed before the tests. You write a file of your own, name it in
`config.toml`, and kiln writes the call to it.

| To do this | Use |
| -- | -- |
| turn a check on or off, or set its policy | `[ci]` and `[ci.checks]` |
| add steps to the setup of kiln's jobs | `[ci.hooks] setup` |
| add a job of your own | `[[ci.jobs]]` |

The `[ci]` keys are `sonar`, `release`, `doctor_full`, `sonar_exclusions` and
`sonar_coverage_exclusions`. `setup` lists local composite actions, named groups
of steps, as `./.github/actions/<name>`. The generated setup action runs them
last, so every job that uses it gets them.

You may also keep a workflow of your own beside `ci.yml`, but only for a
scheduled run or one that nothing waits for, because `ci-ok` does not know about
it. Dependabot, GitHub's dependency updater, keeps its action pins current. It
ignores the actions kiln pins, because an update there would edit a file kiln
owns, and `task lint` would fail.

### `[ci.checks]`

```toml
[ci.checks]
licenses = { deny = ["GPL", "GPL-*", "AGPL", "AGPL-*", "UNKNOWN"], ignore = ["some-package"] }
secret-scan = true
umbrella-release = false
scorecard = false
```

The keys are the configured checks of the table above, the same for every
archetype. A value is `true`, `false` or, for `licenses`, a table with its
policy. A standard or derived check has no switch, and naming one is an error.
`pip-audit` is the exception: it is always on, but takes a table of
vulnerabilities to ignore. `sonar`, `release` and `doctor_full` stay under
`[ci]`.

Three checks are off by default:

- **`scorecard`** writes `.github/workflows/scorecard.yml`, for a public
  repository. It runs OpenSSF Scorecard every week, or when you start it, and
  uploads the result (SARIF) to GitHub's Code scanning. It only reports, so
  `ci-ok` never waits for it.
- **`umbrella-release`** adds the `umbrella` job (`task ci:release:umbrella`),
  which creates one GitHub release, `release-<n>`, for the newest release page
  whose **Status** is `shipped`, if it has none. Release pages are under
  `docs/releases/`.
- **`release-evidence`** adds the `evidence` job (`task ci:release:evidence`),
  which records the result of each security control.

`ci-ok` waits for `umbrella` and `evidence`, but `checks-ok` does not, because
they run after the release. kiln refuses both with `[ci] release = "none"`,
because there is no release for them to follow, and with `[docs] work = false`,
which turns off the release pages that both read.

`umbrella` runs on a push to `main`, after `checks-ok` and unless `release`
failed. It also runs when `release` was skipped, so a push that only marks a
page `shipped` creates its release. The tag goes on that push's commit, not on
the one that published the packages. An older shipped page without a GitHub
release only gets a notice.

### `[[ci.jobs]]` and `required`

```toml
[[ci.jobs]]
name = "broker-profile"
uses = "./.github/workflows/broker-profile.yml"
events = ["pull_request", "push", "workflow_dispatch"]
contents = "read"
required = true
```

kiln writes a job that calls your reusable workflow. The job starts after
`validate`, unless `after_checks` is on.

| Key | Holds | Default |
| -- | -- | -- |
| `name` | the job's name, in kebab-case | none |
| `uses` | your workflow file | none |
| `events` | the events it runs on | all three |
| `contents` | `read` or `write` | `read` |
| `required` | whether `checks-ok` and `ci-ok` wait for it | `true` |
| `scoped` | whether a docs-only change skips it | `false` |
| `after_checks` | whether it waits for all of kiln's checks | `false` |

- `name` may not be a job kiln generates.
- `uses` is `./.github/workflows/<file>.yml`. It may not be `ci.yml` or a
  [`_<stage>.yml` file kiln writes](#reusable-workflows).
- `contents = "write"` is for a job that creates releases.
- With `required = true`, a failure of the job stops the release and the merge.
  With `false` the job still runs, but nothing waits for it.
- `scoped` is not available for `docs-site`, which has no job that tells a
  docs-only change apart.
- Use `after_checks = true` for a job that publishes. Without it, a version
  could be out before the secret scan fails. With it, the job starts once
  every check kiln generates has finished, and only if none failed or was
  cancelled. A skipped check counts as passed. The job does not wait for your
  other declared jobs. If it also runs your tests, those tests start later.

The `ci-hooks` check in `task lint` reports an action or workflow file that does
not exist and a workflow that cannot be called. It refuses a `uses` that names a
stage file of kiln's (`ci.hook-reserved`).

### Why the hooks are few

- **There is no "insert at step 4".** Such a step would land in the wrong place
  when kiln's template changed. A named place cannot move silently, and kiln
  adds one only when a repository needs it.
- **There is no separate hook file,** because `config.toml` is already the one
  place where a repository talks to kiln.
- **There is no `[ci] node` switch.** Your Node versions and caching are your
  own, and kiln would have to guess them.
- **`[[ci.jobs]]` has no `task` key.** kiln would then have to write the job's
  checkout and setup, which are your repository's content.

## Details of the generated files

### Reusable workflows

A stage that is large, or that several archetypes share, is a *reusable
workflow*: a file of its own, `.github/workflows/_<stage>.yml`
(`on: workflow_call`), that a job in `ci.yml` calls. kiln owns these files too,
and puts its header in each.

| File | Used by | Why it is separate |
| -- | -- | -- |
| `_integration.yml` | Python | runs per package, with containers |
| `_smoke.yml` | Python, `node-lib` | runs per package in Python |
| `_sonar.yml` | all but `docs-site` | one body and one condition |
| `_release.yml` | one package, `node-lib` | the largest stage |
| `_verify-release.yml` | all but `docs-site` | shared |
| `_docs.yml` | all | Pages permissions in one place |

The other jobs stay in `ci.yml`, because each is short or needs that file's
outputs. A `python-lib` also keeps `release` there. PyPI matches the trusted
publisher, the workflow you allow to upload, against the called file, but checks
the attestation against the calling one. The upload has to run in the top-level
workflow, where the two are the same.

- The job in `ci.yml` grants the permissions, and the called workflow can only
  narrow them. Secrets are passed by name, never with `secrets: inherit`.
- GitHub shows these checks under a longer name, `<caller job> / <job>`. Branch
  protection does not name them, so it stays the same.

### Pages deploys

A deploy to GitHub Pages replaces the whole site, so two jobs that deployed
would erase each other's pages. `docs` is therefore the only one.

A re-run keeps the site that an earlier attempt uploaded. With two uploads of
the same name the deploy fails, so the name carries the number of the attempt.
Deleting the old one instead would need an extra permission. GitHub also
sometimes lists a new upload too late, and the deploy fails because it cannot
find the site. The job then waits and deploys once more.

## Adding a check to kiln

This section is for people who work on kiln. The
[checks table](#checks-by-archetype) comes from the check registry,
`rn_forge/kiln/modules/cicd/registry.py`. To add a check, add a row there and
write its task. If the check changes what a file renders, guard that part of the
template with `{% if "<name>" in checks %}`. `checks` holds the names of the
checks that run for the repository, from `registry.enabled_names(...)`, and both
the task and the CI templates have it.
