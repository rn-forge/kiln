# CI

What the generated CI does in every archetype kiln has, as built now. The model
it follows is [ADR-0016](../adr/ADR-0016.md); the rules it must meet are in
[the standard, section 8](../reference/standard-repo.md#8-ci-shape).

## The model

- **One workflow, one required check.** `ci.yml` is kiln's and a repository
  never edits it. `ci-ok` is the single check branch protection requires; a
  skipped job is not a failure.
- **Every check is a `task` verb first and a job second.** A step runs a `task`,
  never `uv`, `pytest` or another wrapped tool, so a laptop and CI run the
  same commands. The planner is the `kiln-devops` console script
  ([ADR-0017](../adr/ADR-0017.md)), reached through `task ci:*`. The tasks run
  it with `uvx` from the `[kiln] ref` pin, so it is not in the workspace's
  lock; kiln's own repository runs it with `uv run`.
- **A check gets its own job only when it needs** full git history, extra
  permissions, services, a schedule or a fork guard. Otherwise it folds into
  `task validate` or `task lint`.
- **Switches.** A check is *standard* (always on), *derived* (on when the tree
  calls for it, with no key) or *configured* (a key in `config.toml`, with a
  default).
- **One contract, one tool per stack.** Every archetype meets the same flow;
  only what runs under each `task` differs.

## The pinned kiln

CI runs the committed workflows and `task` entrypoints with locked dependencies
and never applies a change ([ADR-0006](../adr/ADR-0006.md)). The kiln it runs is
the commit in `[kiln] ref`, fetched by `uvx` into its own environment, so a
repository with no Python, such as a Node library, runs it the same way. It is
outside the repository's lock: a lock shared with kiln would force the two to
agree on every dependency. A kiln release does nothing until a repository moves
its pin, and a bad one then fails that pull request alone. The committed
`state.json`, `config.toml` and `standard.md` are what CI trusts without
deriving them again; checker code is not committed.

## The planner

`rn_forge.kiln.devops`, run as `kiln-devops`, holds the CI and release logic
([ADR-0017](../adr/ADR-0017.md)). It ships in kiln's wheel, so the workflow kiln
renders and the planner it calls change and release together, and a planner fix
needs no generated file to change. Its core knows neither the CI platform nor
the stack; the uv workspace and GitHub Actions are adapters. Logic that is more
than calling a task lives there, not in workflow shell. It runs only at
development time and in CI, never in a product's runtime.

## Stages

Triggers are the same everywhere: a pull request into the default branch, a push
to it, and `workflow_dispatch`. A newer push to a pull request cancels its run;
default-branch runs queue. `validate` gates every other job.

### Stage vocabulary

Every archetype's `ci.yml` runs the same stages, in this order, then `ci-ok`. An
archetype maps each stage to a stack-specific `task`, or marks it n/a.

| Stage | Means |
| -- | -- |
| `validate` | repository-wide checks, once; gates everything |
| `plan` | selects the units to run. A single-package archetype is a plan of one unit |
| `test` | unit tests (with lint and typecheck where the stack runs them per unit), per selected unit. `python-lib`'s `verify` is renamed `test` |
| `integration` | tests against declared service containers. Replaces the `postgres` and `redis` jobs |
| `smoke` | the built artifact installs and starts or imports |
| `suites` | end-to-end or cross-unit tests |
| `sonar` | coverage and the quality gate |
| `release` | publish, from the default branch only, after every check (`checks-ok`) |
| `verify-release` | install the published release from its registry. Replaces `external-install` and `node-lib`'s `published-install` |
| `docs` | deploy Pages once, after the release stages |

Job names other than `ci-ok` are not required checks, so renaming is safe.

### Job order

| Archetype | `ci.yml` job order | Other workflows |
| -- | -- | -- |
| `python-lib` | `validate` > `dependency-review`, `secret-scan`, `plan` > `test`, `integration`, `smoke`, `suites` > `sonar` > `checks-ok` > `release` > `verify-release`, `docs` > `ci-ok` | none: `docs` is the one Pages deploy |
| `python-tool`, `python-app`, `python-web-api`, `python-web-app` | `validate` > `dependency-review`, `secret-scan`, `plan` > `test`, `integration`, `smoke`, `suites` > `sonar` > `checks-ok` > `release` > `verify-release` > `docs` > `ci-ok` | none: `docs` is the one Pages deploy |
| `node-lib` | `validate` > `dependency-review`, `secret-scan`, `test-cloud` or `test-local` > `sonar`, `smoke` > `checks-ok` > `release` > `verify-release` > `docs` > `ci-ok` | none |
| `docs-site` | `validate` > `dependency-review`, `secret-scan` > `checks-ok` > `docs` > `ci-ok` | none |

A `docs-site` repository runs only `validate`, `dependency-review`,
`secret-scan` and `docs`, gated by `ci-ok`: it has no code to plan, test, scan
or release.

| Job | Runs | Task verb |
| -- | -- | -- |
| `validate` (`python-lib`) | repository-wide checks, once | `task lint`, `task ci:adapters`, `task docs:build` |
| `validate` (single-package Python) | lint, typecheck and the docs build, once | `task ci:validate` |
| `validate` (`node-lib`) | what Nx does not run | `task ci:validate` |
| `dependency-review` | pull requests only; fails on a new dependency with a known vulnerability | none: a pinned action |
| `secret-scan` | `task ci:secret-scan`: gitleaks over the full git history; skipped for a fork's pull request | `[ci.checks] secret-scan`, on |
| `plan` | selects changed packages and their dependents | `task ci:plan` |
| `test` | one leg per selected package; for a single-package Python repository, `task test` | `task ci:test` |
| `integration` | one leg per selected package declaring a service in `[tool.workspace-ci.integration.<service>]`: the task starts the containers, runs the tests, removes them | `task ci:integration` |
| `smoke` | one leg per selected package, plus one per declared extra: the wheel installs and imports | `task ci:smoke` |
| `suites` | the root workspace-wide pytest suites | `task ci:suites` |
| `test-cloud`, `test-local` | `nx affected` on Nx Cloud agents, or on the runner; one runs per `USE_NX_CLOUD`; `node-lib`: skipped for a change only to documentation | `task ci:test` |
| `sonar` | the coverage, then the scan, waiting on the quality gate (a Python repository's `test`, `integration` and `suites` legs upload their coverage and `sonar` combines it, covering only the packages `plan` did not select; a repository that overrides `python:test` or `python:test:coverage` runs `task test:coverage` instead; `node-lib`'s `test-local` uploads its `coverage/` and `sonar` downloads it and tests only the projects without a report, unless `node:test` is overridden, when it runs `task test:coverage`); skipped when `plan` selects no package (a change only to documentation: `docs/`, `mkdocs.yml` and top-level Markdown, at the root or of a member) for the Python archetypes; `node-lib` skips it the same way, through `validate`'s `docs-only` | `task ci:sonar:target`, `task ci:sonar:coverage` (`python-lib`: after the check legs; with an override or on `node-lib`, `task test:coverage` instead; `node-lib`: `task ci:sonar:test`, then `task ci:sonar:reports`) |
| `release` | publishes from the default branch only, after `sonar` | `python-lib`: `task ci:release:build`, `task ci:release:publish`; single-package Python: `task ci:release:state`, `task build`, `task ci:release:publish`; `node-lib`: `task ci:release:*` (see below) |
| `verify-release` | installs what was published, from PyPI (`[ci] release = "pypi"`) or from its git tag, into a clean venv outside the repository and imports it; `python-lib` verifies every new tag, a single-package repository the tag `release` output | `task ci:verify-release` (`kiln-devops verify-release`) |
| `smoke` (`node-lib`) | packs and verifies publishable tarballs; skipped for a change only to documentation, as it needs a test job to succeed | `task ci:smoke` |
| `umbrella` (`[ci.checks] umbrella-release`) | creates the GitHub release `release-<n>` for the newest shipped release page, when it has none, on a push to `main` after `checks-ok` and unless `release` failed; a skipped `release` still lets it run, so a push that only marks a page `shipped` releases it | `task ci:release:umbrella` (`kiln-devops umbrella`) |
| `docs` | deploys Pages once, on a push to the default branch, after `checks-ok` and each of `release` and `verify-release` that is rendered; a skipped release stage still lets it deploy, a failed or cancelled one does not | `python-lib`: `task ci:docs:publish`; single-package Python: `task docs:build`; `node-lib`: `task docs:build`, `task ci:docs:site` |
| `checks-ok` | the pre-release barrier: every job that runs before `release` passed or was skipped | none |
| `ci-ok` | `checks-ok`, and every job after it, passed or was skipped | none |

Older shipped releases without a GitHub release are skipped with a notice, never
backfilled. The release is tagged at the commit that marks its page `shipped`,
not at the commit that published its packages.

### Archetype by stage

| Stage | `python-lib` | `python-tool`, `python-app` | `python-web-api`, `python-web-app` | `node-lib` |
| -- | -- | -- | -- | -- |
| `validate` | `task lint`, `task ci:adapters`, `task docs:build` | `task validate` | `task validate` | `task ci:validate` |
| `plan` | `task ci:plan` | `task ci:plan` (one unit) | `task ci:plan` (one unit) | n/a: Nx computes the affected graph inside `ci:test` |
| `test` | `task ci:test`, a leg per package | `task ci:test` | `task ci:test`; `python-web-app` adds `task node:*` | `task ci:test` (`test-cloud` or `test-local`) |
| `integration` | `task ci:integration`, a leg per package with services | `task ci:integration` when declared | `task ci:integration` when declared | n/a |
| `smoke` | `task ci:smoke`, a leg per package and declared extra | `task ci:smoke` | `task ci:smoke` | `task ci:smoke` |
| `suites` | `task ci:suites` | `task ci:suites` when declared | `task ci:suites` when declared | n/a |
| `sonar` | `task ci:sonar:target`, `task ci:sonar:coverage` | the same | the same | `task ci:sonar:target`, `task ci:sonar:test` (`task test:coverage` with a `node:test` override), `task ci:sonar:reports` |
| `release` | `task ci:release:build`, `task ci:release:publish` | `task ci:release:state`, `task build`, `task ci:release:publish` | the same | `task ci:release:*` |
| `verify-release` | `task ci:verify-release` | `task ci:verify-release` | `task ci:verify-release` | `task ci:verify-release` |
| `docs` | `task ci:docs:publish` | `task docs:build`, then the Pages deploy | the same | `task docs:build`, `task ci:docs:site`, then the Pages deploy |

- `verify-release` installs from the registry the release went to (PyPI with
  `[ci] release = "pypi"`, the git tag with `tag-exists`, the release tarballs
  with `nx-dispatch`). It is not rendered with `[ci] release = "none"`.
- One Sonar guard serves every archetype: Sonar is skipped for a fork's pull
  request and for Dependabot's.

### The pre-release barrier

One job, `checks-ok`, stands between the checks and anything that publishes. It
has `ci-ok`'s logic (`if: always()`; it fails when any needed job failed or was
cancelled, and a skipped job passes), and its `needs` are every job that runs
before `release`: `validate`, `dependency-review`, `secret-scan`, `plan`, the
test stages (`test`, or `node-lib`'s `test-cloud` and `test-local`),
`integration`, `smoke`, `suites`, `sonar`, every configured check's job, and
every `[[ci.jobs]]` with `required = true`, as rendered. The list is written
once, in a template macro.

| Job | `needs` | Runs when |
| -- | -- | -- |
| `release` | `checks-ok` (and `plan`, for its outputs) | `!cancelled() && needs.checks-ok.result == 'success'`, on a push to the default branch |
| `verify-release` | `release` | `release` succeeded and published something (its `tag` output is not empty) |
| `docs` | `checks-ok`, and `release` and `verify-release` where rendered (and `plan` for `python-lib`) | `!cancelled() && needs.checks-ok.result == 'success' && !contains(needs.*.result, 'failure') && !contains(needs.*.result, 'cancelled')`, on a push to the default branch |
| `ci-ok` | `checks-ok`, `release`, `verify-release`, `docs`, as rendered | `always()`; fails on a failed or cancelled need |

- No publishing job uses GitHub's default `success()` over a list of jobs, so
  `node-lib`'s inactive test job (one of `test-cloud` and `test-local` is
  always skipped) never skips the release: `checks-ok` takes the skip.
- A failed check of any kind (the secret scan, a required declared job) blocks
  `release`, not only `ci-ok`.
- `docs` deploys when `release` or `verify-release` was skipped because there
  was nothing to publish, and never before the test stages finish, with or
  without Sonar and a release mode.
- `python-lib` releases nothing when any check fails, including one package's
  leg. With Sonar on this was already so (Sonar is skipped on a failure); with
  Sonar off it no longer releases the passing packages alone.

### Reusable workflows

`ci.yml` stays the one entry workflow and `ci-ok` the one required check. kiln
splits a stage into a reusable workflow, `.github/workflows/_<stage>.yml`
(`on: workflow_call`), when the stage's YAML is large or shared across
archetypes. All of them are rendered by kiln, carry its provenance header, and
are read-only to the repository.

| File | Stage | Why split |
| -- | -- | -- |
| `_integration.yml` | `integration` | a matrix leg with containers; Python archetypes |
| `_smoke.yml` | `smoke` | a matrix leg; Python archetypes |
| `_sonar.yml` | `sonar` | one body, one guard, every archetype |
| `_release.yml` | `release` | the largest stage; one body per release mode; `node-lib` and single-package archetypes |
| `_verify-release.yml` | `verify-release` | every archetype |
| `_docs.yml` | `docs` | every archetype; Pages permissions in one place |

`validate`, `plan`, `test`, `suites`, `dependency-review`, `secret-scan`,
`checks-ok` and `ci-ok` stay in `ci.yml`: each is short or needs `ci.yml`'s
outputs. For a library workspace `release` stays there too: PyPI matches the
trusted publisher on the called workflow and checks the attestation against the
caller, so the upload must run in the top-level workflow.

- The caller job in `ci.yml` grants the permissions; a called workflow can only
  narrow them. Secrets are passed by name, never `secrets: inherit`.
- A reusable workflow's checks appear as `<caller job> / <job>`. Only `ci-ok` is
  required, so no ruleset changes.
- `[[ci.jobs]] uses` may not name a `_<stage>.yml` file kiln renders.

## Pages deploys

`docs` is the one job that deploys Pages, because a deploy replaces the whole
site. A re-run keeps the artifacts of earlier attempts, so the artifact name
carries the run attempt. GitHub sometimes does not list a new artifact in time:
the job waits and deploys once more, without the permission that deleting
artifacts would need.

## Checks by archetype

Switch is S standard, D derived, C configured. Blank means the archetype does
not run the check. Defaults are on unless stated.

The matrix is generated from kiln's check registry
(`rn_forge/kiln/modules/cicd/registry.py`): adding a check is one registry row
plus its task. A check that changes what a file renders also needs an
`{% if "<name>" in checks %}` guard in that template: `checks` is
`registry.enabled_names(...)`, the one set of names that run for the repository,
and is in the context of both the tasks and the CI templates. The same table,
cut to the repository's archetype, is under "CI checks" in
`.rn-forge/kiln/standard.md`.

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
| Nx lint, typecheck, test, build | `task node:*`, `task ci:test` |  |  |  |  | yes | yes |  | S |
| pytest | `task test` | test | yes | yes | yes | yes |  |  | S |
| Services, smoke, suites | `task ci:*` | yes |  |  |  |  |  |  | D: a package declares them |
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
| `internal-ranges` | `task ci:internal-ranges` | yes |  |  |  |  | yes |  | D: two or more workspace members |
| `umbrella-release` | `task ci:release:umbrella` | yes | yes | yes | yes | yes | yes |  | C: `[ci.checks] umbrella-release`, default `false` |
| `release-evidence` | `task ci:release:evidence` | yes | yes | yes | yes | yes | yes |  | C: `[ci.checks] release-evidence`, default `false` |
| `scorecard` | none | yes | yes | yes | yes | yes | yes | yes | C: `[ci.checks] scorecard`, default `false`; public repositories only |

<!-- END derived ci-matrix -->

`kiln doctor --full` runs on every run; with
`[ci] doctor_full = "default-branch"` it runs only on a push to the default
branch and on dispatch. Sonar is skipped for a fork's pull request and for
Dependabot's in every archetype.

## Hooks

A repository reaches the generated CI only through `config.toml`, naming files
it owns.

| Tier | Key | What it does |
| -- | -- | -- |
| Switch a kiln check | `[ci]`: `sonar`, `release`, `doctor_full`, `sonar_exclusions`, `sonar_coverage_exclusions` | Turns a check on or off, or sets its policy |
| Steps inside kiln's jobs | `[ci.hooks] setup` | Local composite actions (`./.github/actions/<name>`) the generated setup action runs last, so every job using it gets them |
| A repository's own job | `[[ci.jobs]]` | Renders a reusable-workflow call that needs `validate` and that `ci-ok` needs unless `required = false` |

A repository-owned workflow is allowed only for a scheduled or non-gating run;
it keeps its own action pins current through Dependabot, which ignores the
actions kiln pins.

The tiers are narrow on purpose. A hook at a named anchor cannot silently move:
a step inserted by number would land in the wrong place when kiln's template
changed, so a new anchor is added only when a repository needs it. There is no
separate hook file, because `config.toml` is already the one place a repository
talks to kiln. There is no `[ci] node` toggle: a repository's Node versions and
caching are its own, and kiln would have to guess them. A `[[ci.jobs]]` entry
has no `task` field, because kiln would then template the job's checkout and
setup, which is rendering the repository's own content.

A `[[ci.jobs]]` entry has `name` (kebab-case, not a job kiln generates), `uses`
(`./.github/workflows/<file>.yml`, not `ci.yml`), `events` (default all three of
`pull_request`, `push`, `workflow_dispatch`) and `contents` (`read`, or `write`
for a job that creates releases) and `scoped` (skips the job on a change only to
documentation; not for `docs-site`). Every entry gates `checks-ok` (hence
`release`) unless `required = false`. `ci-hooks` checks that each hook and job
names a file that exists and, for a job, can be called, and refuses a job whose
`uses` is a `_<stage>.yml` kiln renders (`ci.hook-reserved`).

### `[ci.checks]`

```toml
[ci.checks]
licenses = { deny = ["GPL", "GPL-*", "AGPL", "AGPL-*", "UNKNOWN"], ignore = ["some-package"] }
secret-scan = true
umbrella-release = false
scorecard = false
```

- Keys are the registry's configured checks, the same for every archetype. A
  standard or derived check has no key; naming one is an error.
- `scorecard = true` renders `.github/workflows/scorecard.yml` for a public
  repository: a weekly and dispatchable OpenSSF Scorecard run that uploads its
  SARIF to Code scanning. It reports and does not gate, so `ci-ok` never waits
  for it.
- A value is a boolean or, for a check with a policy (`licenses`), a table.
- A switch outside the table stays where it is: `[ci] sonar`, `release`,
  `doctor_full`.
- `umbrella-release = true` with `[ci] release = "none"` is an error: there is
  no release job to hold the step.

### `[[ci.jobs]]` and `required`

```toml
[[ci.jobs]]
name = "broker-profile"
uses = "./.github/workflows/broker-profile.yml"
events = ["pull_request", "push", "workflow_dispatch"]
contents = "read"
required = true
```

`required` defaults to `true`: the job is in `checks-ok`'s `needs`. `false`
renders the job, still after `validate`, but nothing waits for it.

## Per-archetype detail

Every archetype runs the one flow above: `validate`, then the test stages, then
`sonar`, the `checks-ok` barrier, `release`, `verify-release`, `docs` and
`ci-ok`. What differs is the plan and the tasks under each stage.

### Python archetypes

`python-lib` plans a workspace of many members. `python-tool`, `python-app`,
`python-web-api` and `python-web-app` are a workspace of one member, the root
project, so `plan` selects that member or nothing, and they run the same `test`,
`integration`, `smoke` and `suites` jobs.

- `validate` runs `task ci:validate` (`task lint`, `task typecheck`, and
  `task docs:build` with docs); `python-lib` runs `task lint`,
  `task ci:adapters` and `task docs:build`.
- `test` runs `task test` for a single-package repository, which for
  `python-web-app` includes the frontend (`task node:*`); `python-web-api` and
  `python-web-app` keep the API package under `api_dir`. A change only to
  documentation (`docs/`, `mkdocs.yml` and top-level Markdown, at the root or
  of a member) selects nothing.
- `release` waits for `plan` and `checks-ok`. A single-package repository builds
  with `task build` and publishes with `task ci:release:publish`, after
  `task ci:release:state` decides whether the version is new; `python-lib`
  releases each selected package in dependency order.
- `docs` deploys Pages once, after `checks-ok`, `release` and `verify-release`.

### Library workspaces

A `python-lib` repository gets change-scoped tests, declared jobs, an ordered
release and an install from outside the repository
([ADR-0014](../adr/ADR-0014.md)). The `ci:*` tasks call
[the planner](#the-planner) and are public only because a workflow runs them. A
member's dependency on a sibling is outside the rn-forge allow list, decided by
membership and not by name; what a wheel's consumer resolves still has to be a
range or a URL, so a release that names sibling tags follows them in order.
`sonar-project.properties` lists sources and tests from the configured packages,
so CI passes neither. A repository may write its own import contracts with
[`import_contracts = "own"`](../reference/standard-repo.md#4-the-import-boundary).

### `node-lib`

The setup action calls `nx start-ci-run` before install, when there is no `nx`
yet for a task to call, and the workflow calls `nx fix-ci`. Every other step is
a `task` verb over Nx, and the helpers that assemble the site, write release
notes and verify tarballs are `kiln-devops` subcommands. The publishable
libraries release together as `v<version>`, unless
`release_group = "independent"` gives each project its own
`<project>-v<version>` tag.

`validate` runs `task ci:validate`; `test-cloud` or `test-local` runs
`task ci:test` (Nx's lint, typecheck, test and build on the affected projects);
`sonar` and `smoke` wait for one of them, and `smoke` packs and verifies the
publishable tarballs; `docs` builds the site after `checks-ok`, `release` and
`verify-release`. `checks-ok` and `ci-ok` share one macro (no `jq`): a failed or
cancelled need fails them, and the inactive one of `test-cloud` and `test-local`
is skipped, which passes. Sonar is skipped for Dependabot's pull requests.

The `node-lib` `release` runs on a push to the default branch, after `checks-ok`
only (the inactive one of `test-cloud` and `test-local` is skipped, so the
release does not wait on a test job). [ADR-0015](../adr/ADR-0015.md) records it.

#### Versions in the pull request

The release follows a version bump, as for Python
([ADR-0016](../adr/ADR-0016.md)); nothing is chosen at release time.

| Was a `release.yml` input | Now |
| -- | -- |
| `specifier`, `exact-version` | A developer writes the release notes under `## [Unreleased]` in `CHANGELOG.md` as work closes, then runs `task version -- <patch\|minor\|major\|x.y.z>` in a pull request (`nx release version`, no commit or tag), which moves them under the new version's heading (`kiln-devops changelog`), formats the file, and commits the bump |
| `first-release` | Derived: no `v*` tag exists in the repository |
| `dist-tag` | Derived: `latest` for `x.y.z`; the prerelease identifier for `x.y.z-<id>.<n>` |
| `dry-run` | Gone: `smoke` packs on every pull request; `release` runs only on the default branch |

A Python bump is `kiln-devops bump`: it checks the notes before it changes the
version, so a bump with nothing written stops early. Both stacks stamp the same
heading, `## [x.y.z] - YYYY-MM-DD`, and `kiln-devops notes` reads it back as the
GitHub Release notes. A single-package Python release is the exception: GitHub
generates its notes.

On a push to the default branch, `release` reads the release group's version
`V`. No `vV` tag means a new release: tag `HEAD`, verify, push the tag only,
create the GitHub Release as a draft, publish to npm (`release = "npm"` only),
publish the draft, move `latest`. The GitHub Release is published only after npm
publishing succeeds, so a published release means a finished one. A tag with a
draft (or no) release resumes, and the resume republishes; `nx release publish`
skips any version npm already has. A tag with a published release does nothing.
CI never commits.

### Integration: services as data

A package declares the service containers its tests need in its own
`pyproject.toml`. Nothing in kiln names a database.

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

`plan` emits one `integration` entry per selected package with a non-empty set;
one matrix job runs a leg per entry. The leg's `task ci:integration` starts the
package's containers, waits for their health, runs the package's tests with the
`expose` variables set, and removes the containers.

| Key | Holds |
| -- | -- |
| `image` | Required. |
| `command` | Arguments appended after the image. |
| `ports` | `host:container`, passed to `-p`. |
| `volumes` | `src:dst[:ro]`; `src` is relative to the package directory and made absolute. |
| `health-cmd` | The container's health command. |
| `health-wait` | Seconds to wait for health, default 120, at least 1; sets `--health-retries` to `ceil(health-wait / 2)` and the leg's polling to the same count. |
| `env`, `expose` | Set in the container, set in the environment of the tests. |
| `pytest-args` | Added after the root `pytest-args` for the package's integration run. |

### `python-lib`, event by event

What the workspace pipeline does on each event, and how a release is decided.

#### Triggers

| Event | Runs? |
| -- | -- |
| Pull request into `main` | yes |
| Push to `main` (a merge) | yes |
| `workflow_dispatch`, on any branch | yes |
| Push to any other branch | no, unless a pull request into `main` is open for it |

A newer push to the same pull request cancels the run in progress. Pushes to
`main` queue instead, so a release is never cut off midway.

#### What the plan selects

| Event | Diffed against | Selected |
| -- | -- | -- |
| Pull request | the pull request's base commit | changed packages, plus every package that depends on one |
| Push to `main` | the head of the last green `ci.yml` push run on `main` | the same rule |
| Dispatch | nothing | every package |

- A file under a member's directory selects that member, then its dependents.
- A change only to documentation (`docs/`, `mkdocs.yml` and top-level Markdown,
  at the root or of a member) selects nothing.
- A change anywhere else (the root `pyproject.toml`, `uv.lock`, `.github/`)
  selects every package.
- An empty base, or one that is not an ancestor of `HEAD` (a dispatch, the first
  run after adoption, a force-push), selects every package.

#### Jobs by event

| Job | What it proves | Pull request | Push to `main` | Dispatch |
| -- | -- | -- | -- | -- |
| `validate` | `task lint` (ruff and format, generated-file drift, rn-forge dependency pins, import contracts, task layout, `ci-entrypoint`, docs links, structure and derived regions, markdown), `task ci:adapters`, and the strict docs build of the root and every package site | runs, with `kiln doctor --full` | runs, with `kiln doctor --full` | runs, with `kiln doctor --full` |
| `plan` | the selection above | runs | runs | runs, every package |
| `test`, one per selected package | ruff, pyright and pytest for that member | selected | selected | every package |
| `integration`, one per selected package that declares `[tool.workspace-ci.integration.<service>]` | that member's tests against the service containers it declares | selected | selected | every declaring package |
| `smoke`, one per selected package with no extra, plus one per declared extra | the built wheel, with no extra or with that one extra, installs into a clean venv and imports | selected | selected | every package and declared extra |
| `suites` | the root `[tool.workspace-ci.suites]` pytest runs | always, all suites | always | always |
| `sonar` | whole-workspace coverage, then the scan, waiting on the quality gate | runs; skipped for a fork's pull request | runs, on branch `main` | runs on `main`; skipped on any other branch |
| `release` | each selected package whose checks passed is built with its SBOM (`task ci:release:build`), attested, then published (`task ci:release:publish`) as `<package>-v<version>`, after `sonar` passed | skipped | builds and publishes | skipped |
| `verify-release` | each new release installs from PyPI or its git tag, outside the repository, and imports; a single-package repository runs it only when `release` published (its `tag` output is not empty) | skipped | runs | skipped |
| `docs` | each package tagged at this commit deployed with `mike`, then the root site plus `packages/` to Pages | skipped | runs | skipped |
| `checks-ok` | the pre-release barrier: `validate`, `dependency-review`, `plan`, `test`, `integration`, `smoke`, `suites`, `sonar`, `secret-scan`, and the checks and required jobs, none failed or cancelled | runs | runs | runs |
| `ci-ok` | `checks-ok`, `release`, `verify-release`, `docs`: none failed or cancelled; a skipped job is not a failure | runs | runs | runs |

#### Ordering and gating

```text
validate ─► plan ─┬─► test ────────┐
                  ├─► integration ─┼─► sonar ─► release ─► verify-release
                  ├─► smoke ───────┘                 └───► docs
                  └─► suites
`validate` .. `sonar` ─► checks-ok ─► release
`checks-ok`, `release`, `verify-release`, `docs` ─► ci-ok
```

- Nothing runs unless `validate` passes.
- `sonar` waits for `test`, `integration` and `smoke`, and runs only if none
  failed.
- `checks-ok` waits for every job above it (and the declared checks) and fails
  when any failed or was cancelled; a skipped job passes.
- `release` waits for `plan` and `checks-ok`. It runs only on a push to `main`,
  when the selection is not empty and `checks-ok` succeeded, so a failed check
  of any kind blocks every package. Within a run it decides per package.
- `docs` waits for `checks-ok`, `plan`, `release` and `verify-release`. It runs
  on a push to `main` when `plan` reports a docs site and none of them failed
  or was cancelled, so a push that released nothing still deploys.
- `ci-ok` is the one check branch protection requires, because job names change
  as members come and go.

#### How a release is decided

- Each passing `test`, `integration` and `smoke` leg uploads an `ok-<marker>`
  artifact. `release` publishes a package only when every one of its markers
  exists and every selected package it requires is releasable too. Because
  `release` waits for `checks-ok`, any failed leg holds back the whole run's
  releases; the run is red through `ci-ok`. The markers still guard a leg that
  was skipped for a package that was not selected.
- A package's release notes are its changelog section, and a per-package release
  is never "Latest". An upload that stopped part-way resumes with only the
  files the index lacks.
- Releases follow version bumps. A tag that is already published is skipped; a
  draft is rebuilt from its tag and replaced. A merge that changes a package
  without bumping its version re-verifies it and publishes nothing.
- With `[ci] release = "pypi"`, `ci:release:publish` uploads a package's wheel
  and sdist, with their PEP 740 attestations, to PyPI before it creates that
  package's GitHub release, unless PyPI already has the version. A rerun
  resumes: what PyPI and GitHub have is skipped. A dispatch with `testpypi`
  set builds every releasable package from `HEAD`, uploads each to TestPyPI,
  and creates no tag or release.
- Only a push to `main` publishes, and only after the quality gate. A pull
  request or a dispatch (other than a `testpypi` one) does not run `release`;
  its packaging proof is `smoke`, which installs every selected package's
  wheel with no extras and imports it.

#### Worked example: a docs-only pull request

The selection is empty, so `test`, `integration`, `smoke` and `release` are
skipped. `validate`, which builds the docs strictly, `suites` and `sonar` still
run, and `ci-ok` passes.
