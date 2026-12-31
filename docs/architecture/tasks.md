# Tasks

A Python repository is tested with `pytest` and a TypeScript one with Nx. If you
had to know that before you could check a repository, every one would be a new
thing to learn.

So every repository kiln generates has one way in, `task`. You, an agent and a
workflow step all type the same *root verbs*, such as `task lint` and
`task test`, and never `uv`, `pytest`, `pnpm` or another tool the tasks wrap. A
root verb is only a *wrapper*: it calls tasks in other files, and those run the
tools. [ADR-0007](../adr/ADR-0007.md) records the decision, and
[the standard](../reference/standard-repo.md#1-one-entrypoint) has the exact
rules.

## From `task lint` to the tool

Suppose you type `task lint` in a `python-tool`, one of kiln's *archetypes*
(kinds of repository).

1. go-task, the program behind `task`, opens the root `Taskfile.yml` and finds
   the task `lint`. It is a list of nine calls: `python:lint`,
   `python:lint:imports`, `quality:lint:markdown`, `quality:lint:toml`,
   `quality:lint:yaml`, `kiln:doctor`, `ci:lint:workflows`,
   `python:lint:audit` and `python:lint:licenses`.
1. In the first call, the part before the colon, `python`, is a *namespace*: the
   prefix for the tasks of one file. The `includes:` list in the root file
   says that `python` is `tasks/python.yml`.
1. In that file, the task `lint` holds the real commands:
   `uv run ruff check src tests scripts` and
   `uv run ruff format --check src tests scripts`, without `tests` or
   `scripts` if there is no such folder.
1. `uv run` starts the version of ruff that the repository's lock file names. If
   ruff finds a problem, `task lint` stops there and fails. If not, go-task
   makes the next call.

```mermaid
flowchart TD
    you["You, an agent or CI<br/>task lint"] --> root["Taskfile.yml<br/>lint: nine calls, no commands"]
    root -->|python:lint| python["tasks/python.yml<br/>lint"]
    root -->|quality:lint:toml| quality["tasks/quality.yml<br/>lint:toml"]
    root -->|kiln:doctor| kiln["tasks/kiln.yml<br/>doctor"]
    root -->|the other six| others["Tasks in the python,<br/>quality and ci files"]
    python --> ruff["uv run ruff"]
    quality --> taplo["uv run taplo"]
    kiln --> doctor["kiln doctor,<br/>at the version<br/>this repository uses"]
```

Before each call, `lint` prints a numbered marker such as `[1/9] python:lint`,
so you can see how far it has got. In your own repository, `task --list`
describes what each verb runs.

## The model

**The root file only calls other tasks.** Every entry in it is a `task:` call,
and the commands live in `tasks/<namespace>.yml`. The names you type therefore
stay the same when the tool behind one changes.

**Each file belongs to whatever its tasks are about,** so the command behind a
verb is in one predictable place. There are three kinds of owner:

- A *toolchain* (`python`, `node`, `kiln`) holds all of its own basic tasks.
- A *concern*, a subject every language shares (`docs`, `ci`), holds its tasks,
  including any check that is not one of kiln's own.
- A *service* (`api`, `web`) holds how to run it.

The formatting checks that cover the whole tree share one file, `quality`.
[Formatting](formatting.md) explains them.

**The root file alone names the pinned kiln,** the exact version of kiln this
repository uses. Two variables in its `vars:` hold the commands that run it:
`KILN` for `kiln`, and `DEVOPS` for `kiln-devops`, the program CI uses to plan
its work. go-task passes them to every included file, so a new pin changes only
the root file. No other file declares them, because its own value would hide the
root's.

**A task is public only if somebody outside the task files calls it.** Once a
name is public, renaming it breaks every caller, so kiln keeps those names few
and marks every other task `internal: true`. go-task refuses to run an internal
task from the command line. Renaming one breaks no caller, but it does change
the key you would use to [override](#extending-the-surface) it.

**kiln's own checks are one task.** `kiln:doctor` runs `kiln doctor` once. You
can run it alone, or as part of `task lint`. If each check were a task, a
repository could switch off a single kiln rule by replacing its command. To
change what a rule expects, you change the configuration it reads.

**kiln works out the descriptions and tables from the tasks,** so nobody has to
keep them right by hand. A wrapper's description, its `desc:`, names the checks
it calls for this repository. The task tables in `.rn-forge/kiln/standard.md`,
the rules kiln writes into each repository, come from the task files themselves.

## Files and namespaces

kiln *renders* these files, which means it generates them from its templates and
your configuration. The root file includes each one under its own name, so
`tasks/docs.yml` is the namespace `docs`.

| File | What its tasks do | Public tasks | Rendered for |
| -- | -- | -- | -- |
| `Taskfile.yml` | The root verbs | all | every archetype |
| `tasks/python.yml` | Run uv and the Python tools | none | every archetype |
| `tasks/quality.yml` | Check and format Markdown, TOML and YAML | none | every archetype |
| `tasks/kiln.yml` | Run kiln | `kiln:doctor`, `kiln:diff`, `kiln:apply`, `kiln:pin`, `kiln:upgrade` | every archetype |
| `tasks/workspace.yml` | Print progress, run the tests `validate` needs, remove build outputs | none | every archetype |
| `tasks/ci.yml` | Do CI's work | [the CI surface](#the-ci-surface) | every archetype, with its own body |
| `tasks/docs.yml` | Build the docs site | `docs:build`, `docs:serve`, `docs:generate` | every archetype |
| `tasks/deps.yml` | Upgrade a locked package | `deps:upgrade` | every archetype |
| `tasks/node.yml` | Run pnpm, Nx and Prettier | none | `python-web-app`, `node-lib` |
| `tasks/api.yml` | Run the API | `api:dev`, `api:migrate` | `python-web-api`, `python-web-app` |
| `tasks/web.yml` | Run the frontend | `web:dev`, `web:client` | `python-web-app` |
| `tasks/sonar.yml` | Scan with SonarCloud | `sonar:local` | `[ci] sonar` on |
| `tasks/release.yml` | Write a release's security page | `release:evidence` | `[ci.checks] release-evidence` on |
| your own | Whatever you put there | your own | `[tasks] includes` |

These are the internal tasks in each file:

- **`python`** has `install`, `sync`, `lint`, `lint:imports`, `lint:audit`,
  `lint:licenses`, `format`, `typecheck`, `test`, `test:coverage`, `build`,
  `version` and `clean`. `node-lib` and `docs-site` have no Python product,
  but keep the file because their docs tools are installed with uv.
- **`node`** has `install`, `sync`, `lint`, `lint:format`, `lint:audit`,
  `lint:licenses`, `format`, `typecheck`, `test`, `build`, `e2e` and `clean`.
  In `node-lib` it also has `version`, which the root `version` calls.
- **`quality`** has a `lint:` and a `format:` task for each of its three types.
- **`workspace`** has `clean`, `banner`, `step`, `test` and `test:quick`.
  `validate` prints a numbered `banner` before each of its steps, and `lint`
  prints a `step` marker. A `docs-site` has no `test` and no `test:quick`.
- **`ci`** has `lint:workflows`, which checks the workflow files, and
  `secrets:install`, which downloads the secret scanner.
- **`docs`** has `clean`.
- **`web`** has `client:check`, which fails when the committed API client is out
  of date. It and `web:client` exist only when the backend generates a client.

kiln writes a file of your own once, to get you started, and never again.

## The developer surface

These are the tasks a person runs.

| Task | What it does | Archetypes |
| -- | -- | -- |
| `setup`, `sync`, `clean` | Install, update or remove what is on your machine | all |
| `validate` | Run every check that must pass before a merge | all |
| `validate:quick` | The same without the docs build and the tests marked `slow` | all but `docs-site` |
| `lint`, `format` | Check, or fix formatting | all |
| `typecheck`, `test`, `test:coverage` | Check the code | all but `docs-site` |
| `build` | Build what the repository ships | all |
| `version` | Print or bump the version | all but `docs-site` |
| `docs:build`, `docs:serve`, `docs:generate` | Build, serve or regenerate the docs site | all |
| `deps:upgrade -- <package>` | Upgrade one locked package and install | all |
| `kiln:doctor` | Run kiln's own checks | all |
| `kiln:diff`, `kiln:apply` | Show, or apply, what kiln would change | all |
| `kiln:pin -- <ref>` | Move the pin and apply | all but kiln itself |
| `kiln:upgrade -- <ref>` | Move the pin, then apply and validate | all but kiln itself |
| `sonar:local` | Scan your branch on SonarCloud | all with `[ci] sonar` on |
| `release:evidence` | Write a release's security page | all but `docs-site`, with `release-evidence` on |
| `api:dev` | Run the API | `python-web-api`, `python-web-app` |
| `api:migrate` | Apply the database migrations | the same, with Django |
| `web:dev` | Run the frontend's dev server | `python-web-app` |
| `web:client` | Regenerate the frontend's API client | `python-web-app`, if the backend generates one |
| `dev` | Run `api:dev` and `web:dev` together | `python-web-app` |

The root verbs are the ones without a colon, plus `validate:quick` and
`test:coverage`. There are twelve, and `python-web-app` adds `dev`. A
`docs-site` has seven, because it holds no code to type-check, test or version.
In your own repository, `.rn-forge/kiln/standard.md` has this table for its
archetype alone, with each `desc:` read from the task files.

Some of them need more than a phrase:

- **`validate`** calls `lint`, `typecheck`, `test` and `docs:build`, or only
  `lint` and `docs:build` in a `docs-site`.
- **`clean`** also removes the installed environments. It asks first, unless you
  pass `--yes`, and you need `task setup` afterwards.
- **`build`, `version` and `test`** take a package name after `--` in a
  `python-lib`, which holds several packages, its *members*.
- **`kiln:pin`** takes a tag, a branch or a commit SHA. kiln writes a tag or a
  branch into `[kiln] ref` as its commit, and keeps the name in `track`. The
  task runs `kiln upgrade --pin-and-apply <ref>`, which moves the pin and then
  runs `kiln apply` with the version of kiln at that pin. If the apply fails
  or is interrupted, the pin goes back.
- **`kiln:upgrade`** moves the pin, applies the new kiln's standard, then runs
  `setup`, `format` and `validate`. If any of that fails, kiln restores the
  previous pin, files and locks. With `FORCE=1`, a failure in those last three
  keeps the new pin and files for you to fix, and the task still fails.
- **`sonar:local`** runs the coverage tests, scans the branch you have checked
  out by calling `kiln-devops sonar-local`, and waits for the quality gate.

## The CI surface

Workflow steps call these tasks from the command line, which is the only reason
they are public. You have no reason to. Each `desc:` starts `CI only:`.
[CI](ci.md) says which job runs each one.

A CI task's name has the form `ci:<stage>[:<step>]`, such as
`ci:release:publish`. The first part is a stage of
[the CI contract](../adr/ADR-0016.md) (`validate`, `plan`, `changes`, `test`,
`integration`, `smoke`, `suites`, `sonar`, `release`, `verify-release`, `docs`,
`dist` or `consumer`), or the name of a check that runs only in CI
(`secret-scan`, `internal-ranges` or `adapters`). A second part is a step in
that stage. Some names need explaining:

- `dist` checks the `package.json` of a built Node package, and `consumer`
  installs a packed library the way its users would and tries it.
- `adapters` checks the optional modules a Python package declares.
- `internal-ranges` fails when one package in a repository depends on another at
  a single exact version.
- `ci:release:umbrella` creates one GitHub release for each shipped release
  page, covering the whole repository.

All other task names follow the same pattern, `<namespace>:<level>[:<level>]`:
colons separate levels, and hyphens join words inside one. One idea has one name
in every archetype, and an archetype renders only its own commands behind it.

| Task | Archetypes |
| -- | -- |
| `ci:sonar:target` | all |
| `ci:secret-scan` | all, unless `[ci.checks] secret-scan = false` |
| `ci:validate` | all but `python-lib` |
| `ci:plan`, `ci:test`, `ci:integration`, `ci:smoke`, `ci:suites`, `ci:verify-release`, `ci:release:publish` | the Python archetypes |
| `ci:sonar:coverage` | the Python archetypes, with `[ci] sonar` on |
| `ci:test:frontend` | `python-web-app` |
| `ci:release:state`, `ci:release:source` | the Python archetypes but `python-lib` |
| `ci:adapters`, `ci:release:build`, `ci:docs:publish` | `python-lib` |
| `ci:release:sign` | `python-lib`, with `[ci] release = "pypi"` |
| `ci:internal-ranges` | `node-lib`, and `python-lib` with two or more members |
| `ci:dist:resolve`, `ci:dist:verify`, `ci:consumer` | `node-lib`, `python-web-app` |
| `ci:changes`, `ci:test`, `ci:test:has-e2e`, `ci:test:playwright`, `ci:test:playwright-deps`, `ci:smoke`, `ci:sonar:reports`, `ci:sonar:test`, `ci:docs:site` | `node-lib` |
| `ci:release:state`, `ci:release:author`, `ci:release:tag`, `ci:release:verify`, `ci:release:push`, `ci:release:sbom`, `ci:release:github`, `ci:release:finalize`, `ci:release:latest`, `ci:verify-release` | `node-lib`, when it releases |
| `ci:release:publish` | `node-lib`, with `[ci] release = "npm"` |
| `ci:release:umbrella` | all but `docs-site`, with `umbrella-release` on |
| `ci:release:evidence` | all but `docs-site`, with `release-evidence` on |

The Python archetypes are the five whose names start with `python-`. Three rows
have a further condition:

- `ci:sonar:coverage` reuses the coverage the test jobs measured, so kiln leaves
  it out if you override `python:test` or `python:test:coverage`.
- `ci:sonar:test` does the same for `node-lib`, so it needs `[ci] sonar` on and
  no override of `node:test`.
- A `node-lib` releases when `[ci] release` is `"nx-dispatch"` or `"npm"`.
  `ci:release:latest` moves a release called `latest` to the newest version,
  so projects that release independently, with no one version between them, do
  not have it.

To check a row, run `task --list` in a generated repository of that archetype.

## The gate

`task validate` is the *gate*: the checks that must pass before work moves on.
If a slip in a template dropped one of them, the gate would go on passing while
it checked less. So each archetype lists the tasks that `validate` must reach,
directly or through another task, as `required_validate` in its
`archetype.toml`. A test in kiln holds every archetype to its list. In your
repository, editing one out is *drift*, a change to something kiln owns, and
`task lint` reports it.

`validate` reaches `test` through `workspace:test`, which skips tests that have
already passed on the same code
([`kiln-devops tested`](../reference/kiln-devops.md#tested)).

Every archetype requires `kiln:doctor`, `ci:lint:workflows`,
`quality:lint:markdown`, `quality:lint:toml` and `quality:lint:yaml`. The others
depend on the archetype:

| Archetype | Also required |
| -- | -- |
| `python-lib`, `python-tool`, `python-app`, `python-web-api` | `python:lint`, `python:lint:imports`, `python:lint:audit`, `python:typecheck`, `python:test` |
| `python-web-app` | the same, plus `node:lint`, `node:typecheck`, `node:test` |
| `node-lib` | `node:lint`, `node:lint:audit`, `node:typecheck`, `node:test` |
| `docs-site` | nothing more |

Every archetype also requires `docs:build`, and the licences task while the
`licenses` check is on: `node:lint:licenses` for `node-lib`,
`python:lint:licenses` for the others. An archetype adds to the list and never
removes from it.

## Extending the surface

Your repository has work of its own, but the generated task files are kiln's. So
you change the tasks in `.rn-forge/kiln/config.toml`, and `task kiln:apply`
writes the result into the files:

```toml
[tasks]
includes = [{ namespace = "my", taskfile = "tasks/my.yml" }]

[tasks.extra_refs]
validate = ["my:check"]

[tasks.command_overrides]
"python:test" = "uv run pytest -q tests/unit"
```

Here `task validate` also runs the `check` task in your own `tasks/my.yml`, and
`task test` runs only the tests in `tests/unit`.

- **`[tasks] includes`** connects a task file of yours to the root file, under a
  namespace you choose. kiln refuses a namespace it generates itself when it
  loads the config.
- **`[tasks.extra_refs]`** adds calls to a root verb. The key is a root verb
  your archetype has, and never `dev`. A `docs-site`, for example, has no
  `test`, so kiln refuses a `test` entry there, which could never run. Each
  target is a root verb, or a task in a namespace that kiln generates or
  `includes` declares. Your calls come after kiln's, except in `clean`, where
  they come first, while `uv` and `pnpm` still work.
- **`[tasks.command_overrides]`** replaces the command of one task and leaves
  the tasks beside it alone. The key is the task's name.

These tasks take an override:

| Namespace | Tasks |
| -- | -- |
| `python` | `install`, `lint`, `lint:imports`, `format`, `typecheck`, `test`, `test:coverage`, `build`, `version`, `clean` |
| `node` | `install`, `lint`, `lint:format`, `format`, `typecheck`, `test`, `build`, `e2e`, `clean` |
| `quality` | all six |
| `docs` | `build`, `serve`, `generate`, `clean` |
| `workspace` | `clean` |
| `ci` | `lint:workflows` |
| `api`, `web` | `dev` |

kiln refuses a key for a task your archetype does not render. The error says
`unknown task` and lists the accepted keys. An override of `web:dev` replaces
the whole command, including the `API_PORT` that tells the frontend where the
API is.

### Checks you cannot override

The dependency audits, the licences check, the secret scan and the internal
ranges check take no override. Replacing one with a command that does nothing
would turn it off while the configuration still said it was on.

You set the policy of a check under `[ci.checks]`, because `[tasks]` holds only
how tasks connect. `[ci.checks] licenses` is the licences policy.
`[ci.checks] pip-audit` is a table of the advisories you accept: its `ignore`
entries each have an `id` and a `reason`. It is never a boolean, because the
audit always stays on.

## What `task-layout` checks

A task file or an extra call of your own can break `task` in ways kiln's tests
never see, so `kiln doctor` has a `task-layout` check. It reads the files in
`[tasks] includes` and the calls in `[tasks.extra_refs]`. A loop can also run
through kiln's own calls, for example when you add `validate` to `lint`, so the
check reads your committed `Taskfile.yml` and the task files it includes too.
With neither setting it reports nothing. kiln's own tests hold the shape of the
generated files, and in your repository the drift check does.

| Finding | What it means |
| -- | -- |
| `taskgraph.missing-include` | A declared include names a file that does not exist |
| `taskgraph.unresolved` | An `extra_refs` target names a task its include does not define |
| `taskgraph.cycle` | Tasks and root verbs call each other in a loop |

## For people changing kiln

`modules/tasks/artifacts.py` renders the task files from
`modules/tasks/templates/`, and `modules/tasks/surface.py` reads the result to
build the tables in the standard.

`config.for_config` adds `docs:build` and the licences task to an archetype's
`required_validate`. The licences switch belongs to the CI module, which other
modules may not import. So `for_config` reads it from
`KilnConfig.licenses_enabled`, which looks in `[ci.checks]` through
`registry.enabled_names`.
