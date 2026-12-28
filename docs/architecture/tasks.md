# Tasks

The task surface kiln generates in every archetype it has, as built now. The
model is [ADR-0007](../adr/ADR-0007.md); the rules it must meet are in
[the standard, section 1](../reference/standard-repo.md#1-one-entrypoint).

## The model

- **`task` is the only entrypoint.** A human, an agent and a workflow step run
  the same `task` verbs, never `uv`, `pytest`, `pnpm` or another wrapped tool.
- **The root `Taskfile.yml` holds wrappers only.** Each `cmds:` entry is a
  `task:` call into a namespace file; the commands live in `tasks/<ns>.yml`.
- **The root file names the pinned kiln once.** Its `vars:` hold `KILN` and
  `DEVOPS`, which go-task passes to every included file, so a pin changes the
  root file alone. No namespace file declares them; one that did would shadow
  the root's.
- **A file belongs to whatever owns its tasks.** A toolchain (`python`, `node`,
  `kiln`) holds all of its primitives; a concern (`docs`, `ci`) holds the
  checks that are not kiln's; a service (`api`, `web`) holds how to run it.
- **Two public surfaces.** The developer surface is the eleven root verbs, the
  `docs:` verbs, `kiln:diff`, `kiln:apply`, `kiln:pin`, `kiln:upgrade`,
  `api:*`, `web:dev`, `web:client`, `sonar:local` and `release:evidence`. The
  CI surface is every public `ci:` task. They are public only because a
  workflow step runs them from the command line, and go-task refuses to run an
  internal task that way. Each `desc:` starts `CI only:`. Every other task is
  `internal: true`.
- **A supply-chain check, or a check the registry switches, has no
  `command_overrides` key.** That is the dependency audits, the licences
  check, the secret scan and internal ranges: their switch and policy are the
  only ways to change them, because an override would turn a check off without
  the configuration saying so.
- **One task for kiln's checks.** `kiln:doctor` runs `kiln doctor` once, so a
  repository cannot switch off a single kiln rule; it changes the
  configuration the rule reads. Formatting checks over the whole tree share
  one file.
- **The names are a compatibility surface.** Renaming a public verb breaks every
  caller; renaming an internal task breaks no caller but renames its override
  key.
- **The gate is derived.** `required_validate` names the tasks that must stay
  reachable from `validate`. A render test in kiln holds every archetype to
  it, and the files that wire it are managed, so editing them out is drift.
- **Descriptions say what runs.** A wrapper's `desc:` names every check it calls
  for this repository.
- **The standard's task tables are derived** from the rendered task files
  (`modules/tasks/surface.py`), not copied by hand.

## Files and namespaces

`modules/tasks/artifacts.py` renders `Taskfile.yml` and the files below from
templates in `modules/tasks/templates/`. Each namespace is included by the root
file under its own name.

| File | Namespace | Holds | Public tasks | Rendered for |
| -- | -- | -- | -- | -- |
| `Taskfile.yml` | none | The eleven root verbs, as wrappers | all eleven | every archetype |
| `tasks/python.yml` | `python` | install, lint, `lint:imports`, `lint:audit`, `lint:licenses`, format, typecheck, test, `test:coverage`, build, version | none | every archetype; `node-lib` keeps it for the docs tooling |
| `tasks/quality.yml` | `quality` | Markdown, TOML and YAML formatting checks and formatters | none | every archetype |
| `tasks/kiln.yml` | `kiln` | `doctor` (one internal task), `diff`, `apply`, `pin`, `upgrade` | `kiln:diff`, `kiln:apply`, `kiln:pin`, `kiln:upgrade` | every archetype |
| `tasks/workspace.yml` | `workspace` | `banner` (internal; the numbered banner `validate` prints before each step), `step` (internal; the numbered marker `lint` prints before each step), `clean` | none | every archetype |
| `tasks/ci.yml` | `ci` | `lint:workflows` and `secrets:install` (internal); the CI surface | the CI surface | every archetype; the body differs |
| `tasks/sonar.yml` | `sonar` | `local`, the developer's SonarCloud scan, calling `kiln-devops sonar-local` | `sonar:local` | `[ci] sonar` on |
| `tasks/release.yml` | `release` | `evidence`, rendering a release's security page | `release:evidence` | `[ci.checks] release-evidence` on |
| `tasks/docs.yml` | `docs` | `build`, `serve`, `generate`, and `clean` (internal) | the first three | every repository |
| `tasks/node.yml` | `node` | install, lint, `lint:audit`, `lint:licenses`, test, build, typecheck, e2e, `version` (`node-lib`; the internal primitive behind the root `version`) | none | `python-web-app`, `node-lib` |
| `tasks/api.yml` | `api` | `dev`, and `migrate` for Django | `api:dev`, `api:migrate` | `python-web-api`, `python-web-app` |
| `tasks/web.yml` | `web` | `dev`, and `client` with `client:check` for a backend that generates a client | `web:dev`, `web:client` | `python-web-app` |
| `<repo's own>` | `[tasks] includes` | whatever the repository puts there | its own | seeded once, then the repository's |

Each include of a repository's own is a seeded file: kiln writes it once and
never again.

## The developer surface

| Task | What it does | Archetypes |
| -- | -- | -- |
| `setup`, `sync`, `validate`, `lint`, `format`, `typecheck`, `test`, `test:coverage`, `build`, `clean`, `version` | The eleven root verbs; `clean` also removes the installed environments, asks first (`--yes` skips) and needs `task setup` after. `docs-site` renders seven: no `typecheck`, `test`, `test:coverage` or `version` | all |
| `docs:build`, `docs:serve`, `docs:generate` | Build, serve and regenerate the MkDocs site | all |
| `kiln:diff`, `kiln:apply` | Show or apply the difference from a fresh render | all |
| `kiln:pin -- <ref>` | Move `[kiln] ref` to another ref (tag, branch or SHA), a tag or branch written as its commit with the name in `track`, and re-render with the kiln at that ref: `kiln upgrade --pin-only <ref>`, then `kiln apply` with the kiln at `kiln upgrade --show`. Not rendered in kiln's own repository | all but kiln |
| `kiln:upgrade -- <ref>` | Move the pin to `<ref>`, apply the new kiln's standard, then run `setup`, `format` and `validate`; a failure restores the previous pin, files and locks unless `FORCE=1`. Not rendered in kiln's own repository | all but kiln |
| `sonar:local` | Run the coverage tests and scan the checked-out branch on SonarCloud, awaiting the quality gate | all with `[ci] sonar` on |
| `api:dev` (`api:migrate` for Django) | Run the API service | `python-web-api`, `python-web-app` |
| `web:dev` | Run the frontend dev server | `python-web-app` |
| `dev` | Run `api:dev` and `web:dev` together | `python-web-app` |

`validate` calls `lint`, `typecheck`, `test` and `docs:build`. In `python-lib`,
`build` and `version` take a package name after `--`. The rendered
`.rn-forge/kiln/standard.md` carries the table for the repository's own
archetype, with each `desc:` read from the task files.

## The CI surface

Workflow steps call these. A developer has no reason to. Which archetypes render
a task is read from the golden cells' `task --list`.

| Task | Archetypes |
| -- | -- |
| `ci:sonar:target`, `ci:secret-scan` | all; `ci:secret-scan` unless `[ci.checks] secret-scan = false` |
| `ci:sonar:coverage` | the Python archetypes with `[ci] sonar` on, unless `python:test` or `python:test:coverage` is overridden |
| `ci:release:umbrella` | with the `umbrella-release` check on |
| `ci:plan`, `ci:test`, `ci:integration`, `ci:smoke`, `ci:suites`, `ci:verify-release`, `ci:release:publish` | every Python archetype |
| `ci:validate` | every archetype but `python-lib` |
| `ci:release:state`, `ci:release:source` | `python-tool`, `python-app`, `python-web-api`, `python-web-app` |
| `ci:adapters`, `ci:release:build` | `python-lib` |
| `ci:internal-ranges` | `python-lib`, with two or more members; always in `node-lib` |
| `ci:release:sign` | `python-lib`, with `[ci] release = "pypi"` |
| `ci:docs:publish` | `python-lib` |
| `ci:dist:resolve`, `ci:dist:verify`, `ci:consumer` | `node-lib`, `python-web-app` |
| `ci:changes`, `ci:sonar:reports` | `node-lib` |
| `ci:test`, `ci:test:has-e2e`, `ci:test:playwright`, `ci:test:playwright-deps`, `ci:smoke`, `ci:sonar:test` | `node-lib` |
| `ci:release:state`, `:author`, `:tag`, `:verify`, `:push`, `:sbom`, `:github`, `:finalize`, `:latest`, and `ci:verify-release` | `node-lib`, with `[ci] release = "nx-dispatch"` or `"npm"`; no `:latest` with independent releases |
| `ci:release:publish` | `node-lib`, with `[ci] release = "npm"` |
| `ci:docs:site` | `node-lib` |

Task names are one grammar: `<namespace>:<level>[:<level>]`, with colons between
levels and hyphens joining words inside a level. Under `ci:` it is
`ci:<stage>[:<step>]`. The first level is a stage of
[ADR-0016](../adr/ADR-0016.md) (`validate`, `plan`, `changes`, `test`,
`integration`, `smoke`, `suites`, `sonar`, `release`, `verify-release`, `docs`,
`dist`, `consumer`) or the name of a CI-only check (`secret-scan`,
`internal-ranges`, `adapters`); a second level is a step in that stage. Hyphens
join words inside a level. One idea has one name in every archetype, and an
archetype renders only its own body. [CI](ci.md) says which job runs each.

## The gate

`required_validate` is a list in each archetype's `archetype.toml`. The tasks
must stay reachable from `validate`; an archetype adds to the list and never
removes from it.

| Archetype | `required_validate` |
| -- | -- |
| Python (`python-lib`, `python-tool`, `python-app`, `python-web-api`) | `python:lint`, `kiln:doctor`, `python:lint:imports`, `ci:lint:workflows`, `python:lint:audit`, `quality:lint:markdown`, `quality:lint:toml`, `quality:lint:yaml`, `python:typecheck`, `python:test` |
| `python-web-app` | the Python list, plus `node:lint`, `node:typecheck`, `node:test` |
| `node-lib` | `kiln:doctor`, `ci:lint:workflows`, `quality:lint:markdown`, `quality:lint:toml`, `quality:lint:yaml`, `node:lint`, `node:lint:audit`, `node:typecheck`, `node:test` |

`config.for_config` then adds `docs:build`, and the licences task
(`python:lint:licenses`, or `node:lint:licenses` for `node-lib`) when the
`licenses` check is on. A concern module may not import a sibling, so
`for_config` learns the licences switch from `KilnConfig.licenses_enabled`,
which reads `[ci.checks]` through `registry.enabled_names`.

## Extending the surface

A repository reaches the generated tasks only through `config.toml`.

| Key | Effect |
| -- | -- |
| `[tasks] includes` | Wires a repository-owned namespace file (`namespace`, `taskfile`) into the root file. A namespace kiln generates is refused when the config is loaded |
| `[tasks.extra_refs]` | Appends a call to a root verb, keyed by the verb. A target must be a root verb, or a task in a namespace kiln generates or `includes` declares |
| `[tasks.command_overrides]` | Replaces one toolchain primitive's command, keyed by the task name: install, ruff, `lint-imports`, format, pyright, pytest, build, version, each toolchain's cleanup (`workspace:clean`, `python:clean`, `node:clean`, `docs:clean`), the formatters, the workflow linters, the docs verbs and the two dev servers (`api:dev`, `web:dev`); an override of `web:dev` replaces `API_PORT` too. A key for a task the archetype does not render is an error that lists the keys it does |

Check policy lives in `[ci.checks]`, not in `[tasks]`, which holds wiring only:
the licences policy (`[ci.checks] licenses`) and the audit's accepted advisories
(`[ci.checks] pip-audit`, a table of `ignore` entries with `id` and `reason`;
never a boolean, because the audit is standard and stays on).

`command_overrides` has no key for the dependency audits, the licences check,
the secret scan or internal ranges. `python:lint:audit` used to take one; an
override now fails with `unknown task`.

## What `task-layout` checks

`kiln doctor`'s `task-layout` check reads only what the repository owns: the
`tasks.includes` files and each root verb's `extra_refs`. The shape of the
generated files is held by kiln's render tests and, in a repository, by the
drift check.

| Finding | Means |
| -- | -- |
| `taskgraph.missing-include` | A declared include names a file that does not exist |
| `taskgraph.unresolved` | An `extra_refs` target names a task its include does not define |
| `taskgraph.cycle` | The included tasks and the root verbs call each other in a loop |
