# The standard repository

If every repository had its own commands, file layout and CI, you would have to
learn each one before you could change it. kiln gives them all one standard, and
this page is that standard in full: the commands every repository has, which
files kiln owns, what a repository may depend on, what is checked and how it is
configured. It holds the rules and their details. The reasoning behind each rule
is in [the decision log](../adr/index.md).

The rules differ a little by *archetype*, the kind of repository, such as
`python-tool` or `docs-site`. [The catalogue](#archetype-catalogue) lists them
all. Two commands keep a repository to the standard. `kiln apply` writes the
files kiln owns, and you run it as `task kiln:apply`. `kiln doctor` checks the
repository, and `task lint` runs it for you.

You do not need this page to work in a repository. kiln puts a shorter version
into each one, `.rn-forge/kiln/standard.md`, with the same rules for that
repository's archetype. A person or an agent working there can read it without
having to find kiln.

## 1. One entrypoint

You do everything in a repository through one program, `task`, and so do agents
and CI. The same few commands exist everywhere: `task setup` prepares a
checkout, `task format` fixes formatting, and `task validate` runs every check
that must pass. kiln owns the files behind these commands. You add your own work
through configuration, not by editing them ([ADR-0007](../adr/ADR-0007.md)).
[Tasks](../architecture/tasks.md) explains how the files fit together.

**The rule.** Nobody, human, agent or CI, invokes `uv`, `pytest`, `ruff`,
`pyright`, `mkdocs`, `pnpm`, `nx` or `kiln` directly. The `ci-entrypoint` check
in `kiln doctor` enforces this for every workflow file. The exact list of
forbidden tools belongs to the archetype and is in its `archetype.toml` in kiln.
There are two exceptions. The documents and the CI of a `node-lib` may name a
few native commands, listed at the end of this section. And one upgrade has no
task yet, so you [run uv yourself](#3-the-dependency-set).

**The root verbs.** These are the commands with no prefix. A repository with
code has all twelve, and a `docs-site` has seven, listed near the end of this
section:

```text
setup  sync  validate  validate:quick  lint  format  typecheck  test  test:coverage  build  clean  version
```

`validate` is the *gate*, the checks that must pass before work moves on. In a
repository with code it calls `lint`, `typecheck`, `test` and `docs:build`.

`validate:quick` is the shorter gate for while you work: `lint`, `typecheck` and
the tests that are not marked `slow`
([section 5](#5-what-task-validate-proves)).

Three commands look after what is installed on your machine: `sync` brings it up
to date, `setup` prepares a fresh checkout and `clean` throws it away. Every
archetype has all three.

- **`task sync`** installs what the lock files list and prunes the tool caches
  inside the repository. Outside CI it first re-locks if a manifest changed
  (`uv.lock` from `pyproject.toml`, `pnpm-lock.yaml` from `package.json`). Run
  it after a pull or a lock change, as often as you like.
- **`task setup`** is `sync` plus the repository's own `extra_refs.setup` steps,
  the tasks you
  [add to `setup`](../architecture/tasks.md#extending-the-surface) in the
  configuration.
- **`task clean`** removes everything you can regenerate: build outputs, tool
  caches, the docs site, and the installed environments and their caches. It
  asks first; `--yes` skips the question. `task setup` or `task sync` brings
  the environments back. CI never calls `clean`, and a script that does must
  pass `--yes`.

`task version` prints the version. Given a bump, as in `task version -- patch`,
it also moves the notes under `## [Unreleased]` in `CHANGELOG.md` to a new
`## [x.y.z] - YYYY-MM-DD` heading. `kiln doctor` accepts no other shape of
release heading in a `python-lib` package's changelog.

**The other public tasks.** Every repository has three for its docs and one for
its lock files:

```text
docs:build  docs:serve  docs:generate
deps:upgrade
```

`deps:upgrade -- <package>` moves one locked package to the newest version that
your requirements, and those of the packages that use it, allow. Then it
installs what the lock files list, as `sync` does.

The rest depend on the repository:

| Task | Where it exists |
| -- | -- |
| `kiln:doctor`, `kiln:diff`, `kiln:apply` | everywhere |
| `kiln:pin`, `kiln:upgrade` | every repository kiln generates, but not kiln's own |
| `sonar:local` | where `[ci] sonar` is on |
| `release:evidence` | where `[ci.checks] release-evidence`, which records the security checks behind each release, is on |
| `api:dev` | `python-web-api`, `python-web-app` |
| `api:migrate` | the same two, with the Django backend |
| `web:dev` | `python-web-app` |
| `web:client` | `python-web-app`, with the FastAPI backend |
| `dev` | `python-web-app`, as a thirteenth root verb |

`dev` runs `api:dev` and `web:dev` together, as parallel `deps:`. A dev server
blocks, so with `cmds:`, which run in turn, the second would never start.

**The CI surface.** The `ci:*` tasks are CI's, and you have no reason to call
one. They are public only because a workflow step runs them from the command
line, which go-task, the program behind `task`, refuses for an internal task.
Each `desc:` starts `CI only:`.

**How the task files are built.** These rules keep the public commands few and
the command behind each one easy to find:

- Every other task is `internal: true`.
- The root `Taskfile.yml` holds wrappers only. Each of its `cmds:` entries is a
  `task:` call into a *namespace*, the tasks of one `tasks/*.yml` file.
- Every task has a `desc:` that is not empty.
- A task name is `<namespace>:<level>[:<level>]`. Colons separate levels, and
  hyphens join words inside one. Under `ci:` the first level is a
  [CI stage](#8-ci-shape) or the name of a check that runs only in CI.

**The Python toolchain.** Every Python repository uses uv, task, ruff, pyright
in strict mode at zero errors, pytest, import-linter and MkDocs. mypy is not
installed or configured, because every repository already runs pyright and a
switch would gain nothing ([ADR-0002](../adr/ADR-0002.md)). A repository that
wants it needs a decision record of its own.

**What `validate` must reach.** If a slip in a template dropped a check, the
gate would still pass while checking less. So each archetype lists the tasks
that must stay reachable from `validate`, as `required_validate`. A render test
in kiln holds every archetype to this list, with every set of options kiln
tests, those for the docs included:

```text
python-lib, python-tool, python-app, python-web-api:
  python:lint            kiln:doctor
  python:lint:imports    ci:lint:workflows
  python:lint:audit      quality:lint:markdown
  quality:lint:toml      python:typecheck
  python:test            quality:lint:yaml

python-web-app: the Python list, plus
  node:lint  node:typecheck  node:test

node-lib:
  kiln:doctor            ci:lint:workflows
  quality:lint:markdown  quality:lint:toml
  quality:lint:yaml
  node:lint              node:lint:audit
  node:typecheck         node:test

docs-site:
  kiln:doctor            ci:lint:workflows
  quality:lint:markdown  quality:lint:toml
  quality:lint:yaml
```

The configuration adds two more: `docs:build`, always, and the licences task
while `[ci.checks] licenses` is on. That task is `node:lint:licenses` for
`node-lib` and `python:lint:licenses` for the others. An archetype adds to this
list and never removes from it.

**Adding your own work.** kiln would report an edit to a file it owns, so you
attach your own tasks in `.rn-forge/kiln/config.toml`:

| Key | Effect |
| -- | -- |
| `[tasks] includes` | connects a task file of yours to the root Taskfile, under a namespace you choose |
| `[tasks.extra_refs]` | adds calls to a root verb your archetype has. They run after kiln's own calls, except on `clean`, where they run first, while the tools are still installed |
| `[tasks.command_overrides]` | replaces the shell line of one internal task, including each toolchain's cleanup (`workspace:clean`, `python:clean`, `node:clean`, `docs:clean`) and the dev servers `api:dev` and `web:dev` |

You cannot override a dependency audit, the licences check, the secret scan or
the internal ranges check. An override would turn one off without the
configuration saying so.
[Extending the surface](../architecture/tasks.md#extending-the-surface) has an
example.

**Only in a `python-lib`.** `build`, `test` and `version` take a package name
after `--`, as in `task version -- rn-forge-commons`. Without one they act on
every package. To bump a version you must name the package:
`task version -- patch rn-forge-commons`.

**Only in a `docs-site`.** It has no code, so it has seven root verbs
([ADR-0025](../adr/ADR-0025.md)). kiln leaves out `validate:quick`, `typecheck`,
`test`, `test:coverage` and `version`. `build` runs `docs:build`, and `validate`
runs `lint` and `docs:build`.

```text
setup  sync  validate  lint  format  build  clean
```

**Only in a `node-lib`.** Here the rule about direct calls covers workflows and
the gate, but not every document. A document may name a native command that
works on one project and that no verb covers, where it says what the command is
for. Examples are `pnpm exec nx serve <app>`, `pnpm exec nx g …` and
`pnpm exec nx show project <name>`. CI itself calls two Nx Cloud commands
directly ([CI shape](#8-ci-shape)).

Do not run Nx's AI-config generator there (`nx configure-ai-agents`, or an
`nx init`/`nx migrate` step that offers it). It writes a block into `CLAUDE.md`
and `AGENTS.md` that tells readers to run `pnpm nx …`, which this section
forbids. If you find the block, between `<!-- nx configuration start -->` and
`<!-- nx configuration end -->`, delete it, markers included.

## 2. One owner per file, or per block

When two writers share the same bytes, neither can tell an intended change from
a mistake. So every file, or fenced block inside a file, has exactly one owner.
kiln rewrites and checks what it owns, and `task lint` reports an edit you make
there. In a managed file or a block, that edit is called *drift*. Everything
else is yours. kiln starts some of those files for you, and never changes one
that is there. This section says what each kind of ownership means and then who
owns each file. It ends with the parts of the standard that decide which files
there are: the archetypes, the docs sites and the work items
([ADR-0003](../adr/ADR-0003.md)).

Every path kiln writes or reads has one of the kinds below. Where the table says
`kiln apply`, it means every kiln command that applies: `new`, `apply`,
`upgrade`, `configure` and `generate package`.

| Kind | Owner | Written by | Recorded in `state.json` | Checked by |
| -- | -- | -- | -- | -- |
| **managed** | kiln | `kiln apply` | the file's SHA-256 | `generated`: drift if the file differs |
| **block** | kiln, inside the fence; you, the rest of the file | `kiln apply` | the body's SHA-256 and the markers | `generated`: drift if the body differs |
| **derived region** | kiln, inside the fence; you, the rest of the file | `task docs:generate` and `kiln apply` | nothing | `docs-generate`: stale if regenerating it from the repository's inputs differs |
| **seeded** | you, after the first write | `kiln apply`, whenever it is absent | that it was created | nothing, not even that it is there |
| **scaffolded** | you | `kiln new` or `kiln generate package`, once | its path, in `metadata.scaffolded`, by `kiln new` only | nothing |
| **repo** | you | never kiln | nothing | your own tasks |
| **input** | you | you, or a kiln command you run | the hash of its parsed content, as `config_hash` | nothing compares it; `kiln apply` renders from it |
| **baseline** | kiln | `kiln apply` | nothing, because it is the record and never hashes itself | `generated` reads it |
| **derived data** | kiln | kiln, as it runs | nothing | nothing; git ignores it |

- **Block and derived region.** A file has one kind, with two exceptions. A file
  that holds a block is otherwise yours (`.gitignore`, `AGENTS.md`), and a
  file that holds a derived region may also be managed (`mkdocs.yml`). kiln
  computes a derived region from the repository's own inputs, and its fence
  name starts with `derived`.
- **Seeded and scaffolded.** They differ only in who writes them, and so in what
  happens if you delete one. `kiln apply` creates a missing seeded file again,
  and never touches one that is there. A scaffolded file (`pyproject.toml`,
  `README.md`, the first `src/` and `tests/`) is written before the first
  apply and never again.
- **Starter source.** This is the working code `kiln new` puts in a new
  repository. Only `kiln new` writes it, and `kiln apply` does not bring it
  back. A package that `kiln generate package` adds is a bare skeleton without
  any.
- **Input.** `.rn-forge/kiln/config.toml` is the one input. `kiln apply` keeps
  the values you set in it and rewrites the comments and commented defaults
  around them.
- **No kind.** Paths kiln neither writes nor reads, such as `.claude/**`,
  `.codex/**` and installed skills, are not kiln's.
- **Scratch.** `.tmp/` is for anything disposable. git ignores it and
  `task clean` removes it. Tests and tools write their output there, and
  nothing that must last lives there.

`kiln doctor` checks kiln's own files and blocks against what kiln wrote. Over
your files it runs the quality checks of
[section 6](#6-what-kiln-doctor-full-adds). It does not require a seeded file to
be there, and never compares your content with what kiln first wrote. The checks
you configure yourself still run in their own tasks.

**Who owns each file:**

| File or tree | Owner | Kind |
| -- | -- | -- |
| `.rn-forge/kiln/config.toml` | you; committed | input |
| `.rn-forge/kiln/state.json` | kiln; committed, so that CI can compare with it | baseline |
| `.rn-forge/kiln/standard.md` | kiln | managed: the standard for this archetype |
| `.rn-forge/kiln/security-controls.json` | kiln, where `[ci.checks] release-evidence` is on | managed |
| `.rn-forge/kiln/backups/`, `rendered/`, `state.lock` | kiln | derived data |
| `Taskfile.yml`, `tasks/workspace.yml`, `tasks/quality.yml`, `tasks/python.yml`, `tasks/kiln.yml`, `tasks/docs.yml`, `tasks/deps.yml`, `tasks/ci.yml` | kiln | managed |
| `tasks/api.yml` (the web archetypes), `tasks/web.yml` (`python-web-app`), `tasks/node.yml` (`python-web-app`, `node-lib`), `tasks/sonar.yml` and `tasks/release.yml` (where Sonar or `release-evidence` is on) | kiln | managed |
| `tasks/self.yml`, and any file `[tasks] includes` names | you | seeded |
| `.github/workflows/ci.yml` and the `_<stage>.yml` workflows it calls; `.github/workflows/scorecard.yml` (where that check is on); `.github/dependabot.yml`; `.github/actions/setup`; `sonar-project.properties`; `.nx/workflows/agents.yaml` (`node-lib`) | kiln | managed |
| `.editorconfig`; `.prettierrc` (`python-web-app`, `node-lib`) | kiln | managed |
| `.gitignore`; `.prettierignore` (`python-web-app`, `node-lib`) | you; kiln owns the `# BEGIN rn-forge kiln` block | block |
| `.importlinter` (the Python archetypes) | you; kiln owns its block, which holds the import contracts | block |
| `.mdformat.toml`, `.taplo.toml`, `.yamlfmt.yaml`; `openapi-ts.config.ts` (`python-web-app` with FastAPI) | you | seeded |
| `<repo-name>.code-workspace` | you; it starts with one relative folder, `{ "path": "." }` | seeded |
| `pyproject.toml` | you, except a few keys described below | scaffolded |
| `.python-version` | you; kiln writes it when it is missing or older than the minimum, the version kiln writes in a new repository. CI and `uv` use it. `kiln apply` raises an older version to the minimum and writes a missing file, and never touches a newer one; after an apply that raises it, run `task sync` | scaffolded |
| `src/**`, `tests/**` | you; `kiln doctor` does not police their structure | scaffolded |
| `src/<module>/cli.toml` (`python-tool`) | kiln, copied from `config.toml` | managed |
| `README.md` | you; it is for people, with no directive for agents | scaffolded |
| `AGENTS.md` | you; kiln owns the `<!-- BEGIN rn-forge kiln -->` block | block |
| `CLAUDE.md` | you; kiln never writes it | repo |
| `scripts/**` | you alone. Your own lints, such as `check_brand.py` or `check_gate_tags.py`, are called through `[tasks.extra_refs]`. kiln generates nothing here ([ADR-0006](../adr/ADR-0006.md)) | repo |
| `.claude/**`, `.codex/**`, installed skills | not kiln's | none |

The docs tree is split in the same way:

| File or tree | Owner | Kind |
| -- | -- | -- |
| `mkdocs.yml` | kiln owns the whole file. `task docs:generate` rewrites the `# BEGIN derived nav` region inside it. For `python-lib` it carries the `monorepo` plugin | managed |
| `docs/_structure.md`, and `docs/<area>/_structure.md` for each area kiln seeds | kiln, so that every repository has one set of rules | managed |
| `docs/_areas.yml` | you; add areas to it | seeded |
| `docs/index.md` and each other page kiln starts, such as `docs/<area>/index.md`, `docs/reference/index.md`, `docs/releases/index.md`, `docs/specs/index.md`, `docs/specs/epics/index.md` and `docs/specs/ideas/index.md` | you | seeded |
| `docs/adr/kiln/`, and kiln's block in `docs/adr/index.md` | kiln, where [one of its architecture records](#10-kilns-architecture-baseline) applies ([ADR-0010](../adr/ADR-0010.md)); you own the rest of the index | managed, block |
| `docs/runbooks/releasing.md` | kiln, written for the archetype and `[ci] release`, and only where there is a release ([ADR-0023](../adr/ADR-0023.md)) | managed |
| `docs/runbooks/releasing-repo.md` | you; your own release steps, which `releasing.md` links to | seeded |
| The spec board's Releases and Backlog, each release's Scope table, the epic list, and the summary table on each epic and feature page | kiln, through `task docs:generate` ([ADR-0011](../adr/ADR-0011.md), [ADR-0013](../adr/ADR-0013.md)) | derived region |
| `packages/<pkg>/mkdocs.yml`, `packages/<pkg>/docs/**`, `packages/<pkg>/CHANGELOG.md`, `packages/<pkg>/README.md` (`python-lib`) | you; kiln has no block in them ([ADR-0008](../adr/ADR-0008.md)) | scaffolded, when the package is added |

- **The instruction files are split by reader.** `README.md` is for people.
  `AGENTS.md` and `CLAUDE.md` are for agents, and kiln writes the body of
  neither. kiln adds one block to `AGENTS.md`. If the file is missing, the
  first `kiln apply` creates it with that block alone. agentkit, a separate
  rn-forge tool for coding agents, adds blocks of its own to either file. No
  tool that adds a block owns the file, and kiln's checks read only kiln's
  block.
- **`docs/_areas.yml` is yours so that you can add an area kiln has never heard
  of.** kiln checks the docs against your list. The rules for an area you add
  go in an `_structure.md` of your own, which kiln neither writes nor reads.
  In the ones kiln manages, the header that names kiln is an HTML comment, so
  it does not show on the site.
- **`.gitignore` starts with other tools' rules.** `kiln new` copies uv's own
  ignore list into it once, and then Nx's if there is a Node workspace.
- **`pyproject.toml` has a few keys that kiln owns,** because they change with
  kiln and with your dependencies. `kiln apply` rewrites them and leaves the
  rest to you. They are all in `tool.ruff`:
    - In `lint`: `TID251` in `extend-select` and in the per-file ignores of the
      test glob, of `scripts/**` and of each `raw_imports` file, and the
      `flake8-tidy-imports.banned-api` table. The `banned-api` check compares
      them. [Section 4](#4-the-import-boundary) says what they do.
    - `target-version`, in a Python repository whose root is a workspace with no
      package of its own ([why](#where-the-version-lives)). kiln writes it,
      keeps a newer value and raises an older one.

**Changing a managed file.** Change `.rn-forge/kiln/config.toml` and run
`task kiln:apply`.

**If an apply fails,** kiln puts back every file it wrote, folder moves
included, and leaves every other file as it is. If someone edits a file during
the run that kiln was also going to write, kiln restores that file to how it was
before the run, so their edit is lost.

**Backups.** After a successful apply, kiln keeps the 10 newest backup folders
under `.rn-forge/kiln/backups/` and deletes the older ones. `kiln upgrade`
deletes them only once `task setup`, `task format` and `task validate` have
passed, or if the upgrade changed nothing, because until then it may still have
to undo its work.

### The render matrix

This part is for people who change kiln itself. What kiln writes comes from its
Jinja templates, so you change a generated file for everyone by changing its
template. A template alone does not show whether the result works. So kiln
renders whole repositories from it, checks them and has them reviewed, but never
commits them:

1. `task self:golden:render` renders every shipped archetype, with every tested
   set of flags (options such as `--backend`), into the gitignored
   `.goldens/<ref>/`. Each such combination is a *cell*, and the repository
   made for it is its *golden*. `task self:golden:validate` then runs
   `task setup && task validate`, `actionlint` and a strict MkDocs build in
   each golden.
1. The owner reviews and approves the rendered output before a template change
   is done.

On every pull request that changes more than documentation, kiln's CI renders
every cell and validates `python-lib`, `python-web-app`, `node-lib` and
`docs-site`. You validate the others on your own machine.

The files that kiln's own templates render for each cell, without what uv or Nx
adds, are committed under `tests/fixtures/snapshots/`. `task test` fails when
they are stale, and `task self:snapshots:update` rewrites them.

### Archetype catalogue

An archetype fixes what a repository consists of, its toolchain and how it is
released. Flags choose separate capabilities or implementations within that
shape ([ADR-0005](../adr/ADR-0005.md)).

| Archetype | Shape | Release tag |
| -- | -- | -- |
| `python-app` | one uv package; optional internal workspace packages | `v<version>` |
| `python-tool` | a `python-app` that installs itself as a tool; optional internal workspace packages | `v<version>` |
| `python-lib` | uv workspace of independently published packages | `<package>-v<version>` |
| `python-web-api` | API service without a separate frontend; optional embedded admin UI; optional internal workspace packages; `untested`: no adopter | `v<version>` |
| `python-web-app` | API service and pnpm/Nx frontend workspace; optional internal workspace packages | `v<version>` |
| `node-lib` | pnpm/Nx workspace of published libraries, released together by default ([ADR-0015](../adr/ADR-0015.md)) | `v<version>`; with `release_group = "independent"`, each project is released on its own as `<project>-v<version>` |
| `docs-site` | MkDocs site with no code: design documents, specs and decisions; no release ([ADR-0025](../adr/ADR-0025.md)) | none |
| `node-web-app` | pnpm/Nx frontend consuming remote APIs; deferred, so kiln cannot make one yet | `v<version>` |

An *internal* package is one the repository uses itself and never publishes.
`untested` means that no repository uses the archetype, so `kiln new` refuses it
unless you pass `--allow-untested`.

Only `python-tool` installs itself, and for that it adds the lifecycle commands
of `rn-forge-tooling`: `install`, `upgrade`, `uninstall`, `cleanup`, `status`
and `doctor`. Every repository gets a docs site built with MkDocs, and no other
kind. To release, follow the repository's own `docs/runbooks/releasing.md`,
which uses the tag in the table. [Section 9](#9-configuration) marks which
backends and frontends are shipped and which are `untested`, and the
[spec board](../specs/index.md) shows the work planned on the web archetypes.

### Package docs sites

Someone who installs a published package may have only that package, so its docs
must make sense alone. In a `python-lib`, every package therefore has a docs
site of its own. Every other Python archetype has one root site, and the
reference for its internal packages is part of it
([ADR-0008](../adr/ADR-0008.md)).

In a `python-lib`:

- Each package carries `packages/<pkg>/docs/` and `packages/<pkg>/mkdocs.yml`.
  kiln builds the site alone with `--strict`, and `mkdocs-monorepo-plugin`
  also includes it in the root site.
- The build of a single package fails on a link that leaves the package. A link
  the other way works: the docs checks resolve a link from the root docs into
  a package site the way MkDocs mounts it.
- The root `docs/` holds only what concerns several packages.
- Each package has a Keep a Changelog `CHANGELOG.md` with an `## [Unreleased]`
  heading, and a `docs/changelog.md` page in its navigation that includes it.
- Every link in the package's README is absolute, because the README is also the
  package's page on an index such as PyPI.
- `[project.urls]` has an `https` URL for `Documentation`, `Source`, `Changelog`
  and `Issues`. kiln writes them from `[repository] owner` and `name` when the
  package is added.

The `docs-structure` check covers the changelog, its page, the README links and
the URLs.

`kiln new` creates the packages that the configuration of a `python-lib`,
`python-app`, `python-tool`, `python-web-api` or `python-web-app` already lists,
and `kiln generate package` adds more, one at a time. A `python-lib` that lists
none is an empty workspace, and passes its own gate.

**Navigation.** In every archetype, each area in `docs/_areas.yml` is a tab at
the top of the site with its own sidebar ([ADR-0013](../adr/ADR-0013.md)). An
area's `nav` says how its sidebar is filled:

| `nav` | What the sidebar lists |
| -- | -- |
| `children` | the area's pages |
| `index-only` | only its `index.md` |
| `work` | the epic list and the epics ([Epic and release folders](#epic-and-release-folders)) |
| `include` | one `!include` entry per package |

In a `python-lib`, kiln adds the `include` area for the packages itself. It has
no folder under `docs/`. You declare one in `docs/_areas.yml` only to give it
another title or place.

### Epic and release folders

A long list of folders hides the few that are still open. So epics and releases
are grouped in fixed blocks of ten, called *ranges*: `E1-E10`, `E11-E20` and so
on, and the same with `R`. The range follows from the number, so a folder never
moves once it is in place.

| Page | Folder |
| -- | -- |
| Epic `<n>` | `docs/specs/epics/E<a>-E<b>/E<n>-<slug>/` |
| Release `<n>` | `docs/releases/R<a>-R<b>/release-<n>/` |

- A range folder holds only epic folders, or only release folders. It exists
  once it holds one, so a repository's first epic creates `E1-E10/`.
- Its name uses a hyphen, not an en dash, so that paths stay ASCII.
- The state of an epic changes nothing. An open epic in an older range stays
  there.
- `releases/index.md` and `releases/_structure.md` stay at the top of
  `releases/`.
- A release's tag is the name of its folder, `release-<n>`, without the range.

`kiln doctor` fails an epic or release folder outside its range folder, a range
folder whose bounds are not a block of ten, and a `release-0/` inside a range.
Only kiln has a release 0, and it is the one exception to the ranges: it stays
at `docs/releases/release-0/`.

**What the site shows.** The specs sidebar has one group per range, with open
and closed epics together. The groups are collapsed unless the theme turns on
`navigation.expand`, which kiln does not. The releases area is `index-only`, so
its sidebar shows only `releases/index.md`, which links the releases.
`epics/index.md` lists the epics twice. **By status** has a table for each state
other than `Closed`, and **By number** has a table for each range with every
epic in it.

**In CI,** `kiln-devops`, the program that holds kiln's CI logic, reads release
pages to cut GitHub releases and to write `security.md`. It finds a release's
folder through its range.

**Folders from before the ranges.** If `kiln apply` finds an epic folder
directly under `epics/`, or a release folder other than `release-0/` directly
under `releases/`, it moves the folder into its range. It then fixes what
pointed to the old place, in your files too:

- For an epic, it rewrites every relative Markdown link, and every
  `specs/epics/` path in any file.
- For a release, it rewrites the Markdown links, and each `releases/release-<n>`
  path in a Markdown file. It leaves other files alone.

It changes only link targets and paths, never the text around them. When no
folder is left outside a range, it does nothing.

### The work-item switch

kiln manages epics, features, stories and releases as pages under `docs/`, and
builds the boards from them ([ADR-0011](../adr/ADR-0011.md)). A repository that
does not use them can turn this off with `[docs] work = false`. The default is
`true`.

With `false`:

- `kiln new` and `kiln apply` create nothing under `docs/specs/` or
  `docs/releases/`. A page already there stays as it is. That includes the two
  `_structure.md` files, which kiln no longer manages or checks.
- The navigation has no `work` area and no `releases` area. kiln builds no
  board, epic list, scope table or feature table.
- No check reads a page under `docs/specs/` or `docs/releases/`, and no
  migration, a step that brings an older repository up to date, moves or
  fences one.
- The pages kiln manages, `standard.md` and kiln's block in `AGENTS.md` leave
  the work items out.
- kiln refuses `[ci.checks] release-evidence` and `umbrella-release`, which
  creates a GitHub release from the newest shipped release page. Both read
  release pages.

`docs/_areas.yml` keeps its `releases` and `specs` entries either way. If you
set the key back to `true`, kiln manages the two `_structure.md` files again.
`kiln apply` asks before it takes them over. In a script, pass `--force <path>`.

## 3. The dependency set

Each archetype names the rn-forge libraries a repository must use and the others
it may use. You normally declare each one as a version range from PyPI with an
upper limit, so that no breaking release arrives untested. A pinned git URL is
also accepted. kiln writes the ranges once and you own them from then on. kiln
itself is never one of your dependencies. The `rn-forge-deps` check in
`kiln doctor` holds what you declare to these rules.

An archetype carries the libraries that a repository of its shape is built on
([ADR-0005](../adr/ADR-0005.md)):

| Archetype | Required | Allowed | Dev |
| -- | -- | -- | -- |
| `python-lib` | `rn-forge-commons`, in at least one published package | `rn-forge-commons`, `rn-forge-tooling` | the `docs` group adds `mkdocs-monorepo-plugin` |
| `python-app` | `rn-forge-commons`, `rn-forge-cli` | the required set, plus `rn-forge-data` | — |
| `python-tool` | `rn-forge-commons`, `rn-forge-cli`, `rn-forge-tooling` | the required set, plus `rn-forge-data` | — |
| `python-web-api` · `python-web-app`, `backend = "django"` | `rn-forge-commons`, `rn-forge-cli`, `rn-forge-web`, `rn-forge-django` | the required set, plus `rn-forge-auth`, `rn-forge-sqlalchemy`, `rn-forge-data` | — |
| `python-web-api` · `python-web-app`, `backend = "fastapi"` | `rn-forge-commons`, `rn-forge-cli`, `rn-forge-web`, `rn-forge-fastapi` | the required set, plus `rn-forge-auth`, `rn-forge-sqlalchemy`, `rn-forge-data` | — |
| `node-lib` | — | — | MkDocs and mdformat, through a root `pyproject.toml` with no package |
| `docs-site` | — | — | MkDocs and mdformat, through a root `pyproject.toml` with no package |

A repository takes the highest layer it needs and no more. The libraries come
from pykit, the repository of rn-forge's shared Python libraries, which decides
what goes in each. In short:

- `rn-forge-commons` holds what suits any program, including the engine that
  generates files and the templates.
- `rn-forge-cli` holds the process and command-line shape.
- `rn-forge-tooling` holds what a program needs to install, upgrade and remove
  itself.
- `rn-forge-web` holds the format of HTTP requests and responses, without a
  framework. It needs only commons, and `rn-forge-django` and
  `rn-forge-fastapi` are built on it.

[The workspace](../architecture/workspace.md) describes them in full.

**How a requirement is written.** The usual form is a version range that uv
resolves from PyPI, its default index ([ADR-0018](../adr/ADR-0018.md)):

```toml
[project]
dependencies = ["rn-forge-commons>=0.10.6,<0.11"]
```

- The ceiling is the next breaking release: the next minor before 1.0, the next
  major from 1.0.
- A git direct URL that names a tag or a commit is also accepted. A bare name,
  or a range with no ceiling, is not.
- Declare no index for rn-forge packages. The check rejects a
  `[[tool.uv.index]]` entry with pykit's retired URL,
  `https://rn-forge.github.io/pykit/simple/`.
- Never put an rn-forge package in `[tool.uv.sources]`. That is a local
  override. It does not survive into a built wheel, so your machine and
  whoever installs the wheel could get different packages. The check rejects
  the entry.

**Who changes a requirement.** `kiln new`, and `kiln generate package` in a
`python-lib`, write each requirement once, with the version kiln names as its
floor. After that it is yours, and Dependabot updates it. `task kiln:upgrade`
changes none of them. To take a pykit release that only adds things, run
`uv lock --upgrade`, which moves every locked version as far as your ranges
allow. No `task` command does this, so it is the exception to
[the rule in section 1](#1-one-entrypoint). To take a breaking one, you change
your own requirements and code.

**What the check reports.** `rn-forge-deps` reads every `pyproject.toml` in the
repository:

| Rule | What is wrong |
| -- | -- |
| **required** | no package in the repository declares a library the archetype requires. In a `python-lib` the check is satisfied once one package does |
| **allowed** | an rn-forge library outside the allowed set is in any dependency list, a dependency group included |
| **pinned or ranged** | a requirement has none of the accepted forms, or is overridden in `[tool.uv.sources]` |
| **no pykit index** | the root declares pykit's retired index |
| **minimum** | a floor is below the lowest release kiln's templates work with. kiln raises this minimum only when a template needs it, so a newer pykit release alone is no finding |
| **kiln stays out of the lock** | `rn-forge-kiln` is in any dependency list |
| **replaced dependency** | a direct dependency is one that an rn-forge package you declare already replaces. This is a warning, and the others are errors |
| `deps.codegen-runtime` | a `[codegen]` extra is in `[project] dependencies` |
| `deps.root-project` | a workspace root that has no package of its own has a `[project]` table |

The required and allowed lists come from the archetype, in kiln.

**How kiln runs instead.** `[kiln] ref` in `config.toml` pins kiln, and `task`
runs it with `uvx` in an environment of its own
([ADR-0006](../adr/ADR-0006.md)). `kiln-devops` ships in kiln's own wheel, so CI
runs it from the same pin ([ADR-0017](../adr/ADR-0017.md)). Your lock holds none
of kiln's dependencies, and the pykit versions kiln needs never limit yours.

**In every repository but a `python-lib`,** the root sets
`[tool.uv] no-sources = true`. pykit's tags sit on different commits, and
pykit's own workspace sources would otherwise make uv resolve a shared
dependency once per tag. `kiln new` writes the line. `kiln apply` does not, so a
repository without it needs it added by hand.

**In a workspace,** a package may depend on its sibling
([ADR-0014](../adr/ADR-0014.md)). A sibling is outside the allowed set and needs
no index entry. In `dependencies` it is still a range or a pinned direct URL,
because that is what a built wheel carries. You may add a `{ workspace = true }`
source for local development, and a dependency group may name the sibling bare.
This is also why pykit passes the check: it contains commons and cannot depend
on it, and a workspace member is exempt.

**With an Angular frontend,** a `python-web-app` (`frontend = "angular"`) also
takes packages from npm that ngkit, rn-forge's repository of Angular libraries,
publishes. `kiln new` adds `@rn-forge/ng` to the root `package.json` once, at
`^` the release kiln names. You own every `@rn-forge/ng*` dependency and the
Angular peers they need, and Dependabot updates them.

| Package | Taken |
| -- | -- |
| `@rn-forge/ng` | written from npm by `kiln new` |
| `@rn-forge/ng-tailwind` · `@rn-forge/ng-bootstrap` | your choice |

### Where the version lives

A repository keeps its version in one place, or in one place per package it
publishes:

| Archetype | Version source |
| -- | -- |
| `python-app`, `python-tool` | the root package |
| `python-web-api`, `python-web-app` | the `<name>-api` member, at `[archetype] api_dir` |
| `python-lib` | each member |
| `node-lib` | the `package.json` of the release group, the projects released together |
| `docs-site` | none |

An internal package (in a `python-app`, `python-tool`, `python-web-api` or
`python-web-app`) is never released alone. It carries `version = "0.0.0"`, which
nothing bumps or tags.

A *virtual* workspace root is one with no package of its own. It has no
`[project]` table, and so no version. `kiln apply` removes the table if it finds
one, and `kiln doctor` reports it (`deps.root-project`). Without that table ruff
cannot tell which Python to target, because it reads `requires-python` only from
the file that holds its configuration. So kiln writes
`[tool.ruff] target-version` there instead. It keeps a value newer than its own
and raises an older one.

## 4. The import boundary

A product never imports another product. What two of them share goes into a
library, and each takes it from there. A product also does not import a
framework or command-line toolkit itself where an rn-forge library already owns
it. Otherwise each product would build its own way of doing the same thing, and
they would drift apart ([ADR-0002](../adr/ADR-0002.md)).

Three checks each catch a part of this. `rn-forge-deps` reports a declared
rn-forge package that your archetype does not allow. `.importlinter` reports a
direct import of the frameworks named below, and ruff an import of a module that
pykit replaces. None of them reports a product from outside rn-forge, and kiln
has no other check for that part.

These rules are for the Python archetypes. A `node-lib` or `docs-site` has no
Python product, and so no `.importlinter`.

**Which rn-forge packages.** The only rn-forge packages a repository may import
are those [section 3](#3-the-dependency-set) allows its archetype. Every other
rn-forge component, kiln included, is run as a separate program or not used at
all. The `rn-forge-deps` check enforces this where the dependency is declared.
import-linter cannot, because it rejects subpackages of external packages.

**Which frameworks.** `.importlinter` holds the other half. Product code imports
no framework or command-line toolkit *directly* (`typer`, `jinja2`, `click`,
`django`, `fastapi`), except the API's own backend. The others arrive through
the rn-forge library that owns them. `python:lint:imports` runs these contracts,
and `task validate` reaches it.

**Inside the repository.** `.importlinter` also holds the boundaries within each
archetype:

- In a `python-lib`, the packages do not import each other, because each is
  published separately.
- In an application with internal packages, those packages may import each
  other, but not the main package, the one the repository releases. With the
  FastAPI backend they do not import the web framework either.
- The [architecture baseline](#10-kilns-architecture-baseline) adds contracts of
  its own.

A `python-lib` may write its contracts itself, with `import_contracts = "own"`.
kiln then renders only the list of root packages, and the repository's own
contracts are its boundary. pykit, for example, holds its library layers this
way: `rn_forge.commons` may not import `rn_forge.cli` or `rn_forge.tooling`, and
`rn_forge.cli` may not import `rn_forge.tooling`.

**Which modules pykit replaces.** Some modules have a better replacement in
pykit, and ruff's `TID251` rule reports an import of the original. Each message
names what to use instead. `kiln apply` renders the `banned-api` table from the
replacement maps that `rn-forge-commons`, `rn-forge-cli` and `rn-forge-tooling`
ship. It keeps only the entries whose replacement is already in the lowest
version you declare, so a ban never asks for something your pykit may not have.

Tests are exempt, and so is the top folder's `scripts/`. If one of your files
must import a replaced module, such as the one place that starts processes, list
it under `raw_imports` in the `[archetype]` table. In pykit's own workspace,
each package that ships a map is exempt in its own source directory.

## 5. What `task validate` proves

`task validate` is the gate: the checks that must pass before work moves on. In
a repository with code it runs `lint`, `typecheck`, `test` and `docs:build`, and
in a `docs-site` only `lint` and `docs:build`. Part of `lint` is `kiln doctor`,
kiln's own checks on the files it owns and on the rules this page sets for
yours.

`task validate` skips the tests when every one has already passed on the same
code, for example after you change only documentation. The suites in
`[tool.workspace-ci.suites]` still run. Documentation is `docs/`, `mkdocs.yml`
and top-level Markdown, so put a test that reads them in a suite. The skip does
not see a change outside the repository, except to the versions of Python and
Node. CI never skips tests this way, and `task test` always runs them.

While you work, `task validate:quick` gives a faster answer. It leaves out the
docs build and every pytest test marked `slow`. You choose those tests: put
`@pytest.mark.slow` above one that takes long. On code that has already passed
`task validate` it skips the tests too, and runs only the suites, without their
slow tests. Its own pass is never remembered, so run `task validate` before you
push.

Vitest has no such mark, so the tests of every Node project run. If you replaced
the test command under `[tasks.command_overrides]`, it runs yours as it is. A
repository made before this command existed can use the mark without any setup.
To stop pytest warning that it does not know the mark, add
`markers = ["slow: left out by task validate:quick"]` under
`[tool.pytest.ini_options]`.

If the gate failed, the end of the output names the task that failed. If that is
`kiln:doctor`, find the message under [kiln's checks](#kilns-checks). Otherwise,
find the task under [the steps of the gate](#the-steps-of-the-gate).

A fresh clone with go-task and the pinned language toolchain can run it after
`task setup`, with no kiln installed, no `$RNF_HOME` and no bootstrap script. CI
runs the same checks with the kiln the repository pins. It only reads: it never
runs `kiln apply` and never writes a generated file
([ADR-0006](../adr/ADR-0006.md)).

### The steps of the gate

Where the last column is empty, the tool's own message says what to change.

| Step | What it proves | How to fix it |
| -- | -- | -- |
| `python:lint` | ruff finds no fault in `src`, `tests` and the top folder's `scripts/`, and the files there are formatted | `task format`, then correct what is left |
| `python:lint:imports` | the [import contracts](#4-the-import-boundary) hold | import through the rn-forge library or the layer the contract allows |
| `quality:lint:markdown` | every Markdown file git does not ignore is formatted, except those `.mdformat.toml` excludes | `task format` |
| `quality:lint:toml` | the same for TOML and `.taplo.toml` | `task format` |
| `quality:lint:yaml` | the same for YAML and `.yamlfmt.yaml` | `task format` |
| `kiln:doctor` | none of kiln's checks reports an error | [kiln's checks](#kilns-checks) |
| `ci:lint:workflows` | `zizmor` finds no security problem under `.github`, and `actionlint` no mistake in a workflow |  |
| `python:lint:audit` | `pip-audit` knows of no vulnerability in a locked dependency; it needs the network | take a fixed version, as below |
| `python:lint:licenses` | no dependency has a licence you deny, where `[ci.checks] licenses` is on | replace the dependency, or add it to `ignore` in that table |
| `python:typecheck` | pyright is clean in strict mode ([ADR-0002](../adr/ADR-0002.md)) |  |
| `python:test` | the tests pass |  |
| `docs:build` | the docs site builds with `--strict` |  |

**A vulnerable dependency.** If you declare it, raise its lowest version in
`pyproject.toml` or `package.json` to a fixed one and run `task sync`, which
locks it again. If another package brings it in, so that only a lock file names
it, run `task deps:upgrade -- <package>`. If you cannot take a fixed version,
you can accept the vulnerability, with a reason, under
[`[[ci.checks.pip-audit.ignore]]`](#9-configuration).

For an npm package with no fixed version, the list is pnpm's own:
`auditConfig.ignoreGhsas` in `pnpm-workspace.yaml`. The repository owns that
file, and kiln adds no setting of its own. Give the reason in a comment:

```yaml
auditConfig:
  ignoreGhsas:
    # <package>, through <the package that needs it>: no fixed version yet.
    # Remove this when one is out.
    - GHSA-xxxx-xxxx-xxxx
```

**Only in a `python-lib`.** `docs:build` builds the root site and then each
package's own site alone, also with `--strict`.

**Only with a frontend.** A `node-lib` has `node:` steps in place of the
`python:` ones, and a `python-web-app` has both: `node:lint`, `node:typecheck`,
`node:test`, `node:lint:licenses`, `node:lint:format` (Prettier) and
`node:lint:audit` (`pnpm audit`, production dependencies only). A
`python-web-app` with the FastAPI backend also has `web:client:check`, which
fails when the committed API client is out of date. `task web:client` writes it
again.

**Only in a `node-lib`.** The sites of its projects are put under the built docs
site, at `api/<project>/` for Compodoc and `storybook/<project>/` for Storybook.
If one of those outputs is missing, putting the site together fails.

### kiln's checks

`task lint` runs `kiln doctor` once, as the task `kiln:doctor`. To run it alone,
use `task kiln:doctor`. `kiln doctor` runs every check, even after one has
failed, and prints a line for each thing it found, a *finding*:

```text
✗ .github/workflows/mine.yml:8: [ci.entrypoint] step invokes `uv` directly — use `task` instead
```

That is the line on a terminal. Where the output is not a terminal, such as in a
CI log, there is no colour or symbol, so the line names the severity instead:

```text
error: .github/workflows/mine.yml:8: [ci.entrypoint] step invokes `uv` directly — use `task` instead
```

The line gives the file, the finding's *code* in brackets and what is wrong. A
code is a fixed name such as `ci.entrypoint`, and you can search this page for
it. The tables below also quote words from each message. A message may wrap in
your terminal, so search for two or three words. Where a message tells you to
run `kiln apply`, run `task kiln:apply`. Run it after any change to
`config.toml` too.

`kiln doctor --json` prints each finding's code with its severity. Every finding
is an error and fails the gate, except three: `kiln.pin-missing` and
`deps.replaced` are warnings, and `kiln.release` is information. The printed
line says which kind it is. On a terminal an error starts with `✗` and a warning
with `!`, and information has no mark. Elsewhere the line starts with `error:`,
`warning:` or `info:`.

**What also stops an apply.** The checks are of two kinds
([ADR-0003](../adr/ADR-0003.md)):

- An **ownership check** reads what kiln owns, and what `config.toml` connects
  to it, such as a task file or a workflow of yours. `kiln new`, `kiln apply`,
  `kiln configure` and `kiln upgrade` run these after they write, and fail on
  an error. An apply then
  [puts the files back](#2-one-owner-per-file-or-per-block). A file whose
  change you declined when `kiln apply` asked does not count. The ownership
  checks are `generated`, `banned-api`, `task-layout` and `ci-hooks`.
- A **quality check** holds your own content to a rule on this page. It fails
  the gate, but it does not undo an apply, because a mistake in your content
  is no reason to stop kiln writing its own files. The other checks are of
  this kind. `task kiln:upgrade` does more than an apply: it ends with
  `task validate`, so there an error of either kind undoes the upgrade, unless
  you pass `FORCE=1`.

#### `generated`

*Ownership check.* It protects the files and blocks kiln owns: each must still
be what kiln last wrote, as recorded in [`state.json`](#7-the-state-baseline).
Otherwise an apply would meet an edit nobody had decided to keep. An edit by
hand usually sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "has drifted" | `artifact.drift` | see the edit with `task kiln:diff -- <path>`. `task kiln:apply -- --force <path>` discards it and keeps a backup. [To keep it](../runbooks/recovering-from-drift.md), change kiln |
| "is malformed" | `artifact.drift` | the markers around kiln's part are damaged. For a whole file, the same as "has drifted". For a block, put the markers back by hand, because kiln cannot tell where its part ends |
| "is missing" | `artifact.missing` | `task kiln:apply -- --force <path>`. If your configuration no longer asks for the deleted file, a plain `task kiln:apply` settles it. In `.importlinter` with other content, first put the two markers back around kiln's part |
| "this is not a kiln repo" | `state.missing` | restore `.rn-forge/kiln/state.json` from git |
| "schema_version is …, and this kiln understands" | `state.schema-version` | `task kiln:upgrade -- <ref>`, to a kiln that reads this `state.json` |
| "has unknown kind" | `state.unknown-kind` | restore `state.json` from git |
| "state must not hash itself" | `state.self-hash` | restore `state.json` from git |

#### `banned-api`

*Ownership check.* It protects the list of modules you should not import because
pykit has a better one. kiln [writes that list](#4-the-import-boundary) into
`pyproject.toml` from the rn-forge versions you declare. So raising one of those
versions usually sets it off, as does editing the list by hand. The list belongs
to ruff's `TID251` rule.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "TID251 keys differ" | `banned-api.stale` | `task kiln:apply` |

#### `task-layout`

*Ownership check.* It protects the calls from kiln's task files into yours,
which would otherwise fail only when someone runs the task. Renaming or moving a
task or a task file without changing `config.toml` usually sets it off. It also
finds a loop that `[tasks.extra_refs]` closes with kiln's own calls, such as
`validate` added to `lint`, because `validate` already calls `lint`.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "points at …, which does not exist" | `taskgraph.missing-include` | create the file, or correct `[tasks] includes` |
| "does not define" | `taskgraph.unresolved` | add the task to your file, or correct [`[tasks.extra_refs]`](#1-one-entrypoint), the calls you add to kiln's commands |
| "task reference cycle" | `taskgraph.cycle` | remove one of the calls in the loop the message prints |

#### `ci-hooks`

*Ownership check.* It protects the calls from kiln's workflows to actions and
workflows of yours, which would otherwise fail only in CI. You declare them in
`config.toml`, under `[ci.hooks] setup` and `[[ci.jobs]]`. Naming one before it
exists, or moving it, usually sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "has no action.yml or action.yaml" | `ci.hook-missing` | add the action, or correct `[ci.hooks] setup` |
| "calls …, which does not exist" | `ci.hook-missing` | add the workflow, or correct the job's `uses` |
| "lacks `workflow_call`" | `ci.hook-not-callable` | add `workflow_call` to the workflow's `on:` |
| "a workflow kiln renders" | `ci.hook-reserved` | call a workflow of your own, not one of kiln's `_<stage>.yml` files |

#### `kiln-pin`

*Quality check.* It protects the pin: the kiln that runs must be the one
`[kiln] ref` names, or two people could get different files from the same
configuration. Running kiln without `task`, or editing `ref` by hand, usually
sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "but kiln … is running" | `kiln.pin-mismatch` | run kiln through `task`. If you edited `ref`, run `task kiln:pin -- <ref>` |
| "pin the kiln this repository runs" | `kiln.pin-missing`, a warning | `task kiln:pin -- <ref>` |
| "pins kiln release" | `kiln.release`, information | nothing: `ref` is the commit of the release in `[kiln] track`, the branch or tag it was taken from |

kiln compares versions if `ref` is a release tag. If it is a commit, kiln
compares commits, where it can tell which one it was installed from. A mismatch
does stop an apply: `kiln apply` and `kiln configure` refuse to start.

#### `config-comments`

*Quality check.* It protects the comments in `.rn-forge/kiln/config.toml`, which
explain each key and show its default. The file must read exactly as kiln would
write it. Adding or changing a comment by hand usually sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "is not as kiln renders it" | `config-comments` | `task kiln:apply`, which keeps your values and drops comments of your own |

#### `rn-forge-deps`

*Quality check.* It protects [the dependency set](#3-the-dependency-set), which
has the rules and their reasons. A hand edit to a `pyproject.toml` usually sets
it off. Fix it in the `pyproject.toml` the message names, unless the table says
otherwise.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "this archetype requires a dependency on" | `deps.required-missing` | add the library to `[project] dependencies`; in a workspace, to those of a member, one of its packages |
| "allowed set" | `deps.not-allowed` | remove the library |
| "rn-forge-kiln is in" | `deps.kiln-in-lock` | remove it; kiln runs from `[kiln] ref` |
| "names no tag or rev" | `deps.unpinned` | name a tag or a commit in the git URL |
| "has no ceiling" | `deps.no-ceiling` | add an upper limit, `<…`, or an exact version, `==…` |
| "without a direct URL or a version range" | `deps.not-direct` | add a version range |
| "overrides an rn-forge dependency" | `deps.shadowing-source` | remove the entry from `[tool.uv.sources]` |
| "pykit's retired index" | `deps.pykit-index` | delete that `[[tool.uv.index]]` table, then run `task setup` |
| "below the minimum" | `deps.below-minimum` | raise the lowest version you accept to the one the message gives |
| "move it to a dependency group" | `deps.codegen-runtime` | move the requirement with the `[codegen]` extra, which only development needs, there |
| "carries no project table" | `deps.root-project` | `task kiln:apply`, which removes the table |
| "the archetype expects it" | `deps.pyproject-missing` | restore the file, or correct `packages` in `config.toml` |
| "directly; use" | `deps.replaced`, a warning | use the rn-forge replacement the message names, unless you declare the package only to fix its version |

#### `ci-entrypoint`

*Quality check.* It protects the rule that
[everything runs through `task`](#1-one-entrypoint), so that CI does what you
can do on your machine. A workflow step that calls `uv`, `kiln` or another tool
your archetype forbids sets it off. The check reads every file in
`.github/workflows/`.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "step invokes … directly" | `ci.entrypoint` | call the `task` command that covers it. If there is none, put the command in a task of [your own](../architecture/tasks.md#extending-the-surface) and call that |

#### `ci-pins`

*Quality check.* It protects CI from code that changes without you and from more
access than a job needs. A tag such as `@v4` can move to other code, and a full
commit cannot. Copying a step or a job from an action's documentation usually
sets it off. The check reads the workflows and actions under `.github/` that
kiln does not own.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "is not pinned to a commit SHA" | `ci.unpinned` | write `uses: <action>@<40-character commit> # <version>`; an action in this repository, `./…`, needs none |
| "has no `permissions:` key" | `ci.permissions` | add `permissions:` to the job, with only what it needs |

#### `docs-generate`

*Quality check.* It protects two things: the *derived regions*, the fenced parts
of files that kiln builds from your pages, such as the navigation and the spec
board; and the metadata tables it builds them from. A *fence* is the pair of
`BEGIN` and `END` markers around a region. A new, renamed or retitled page sets
off the first, and a mistake in an epic, feature or release page the second.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "the derived … is stale" | `docs.nav-stale`, `docs.board-stale`, `docs.epics-stale`, `docs.scope-stale`, `docs.features-stale`, `docs.stories-stale` | `task docs:generate` |
| "has no derived … fence" | `docs.features-markers`, `docs.stories-markers` | `task kiln:apply`, which adds the fence |
| "has no complete derived … fence", "has an incomplete derived … fence" | `docs.board-markers`, `docs.epics-markers`, `docs.scope-markers`, and the two above | put back the missing `BEGIN` or `END` marker |
| "is … but … is …" | `docs.state-contradicts-work` | correct the state of the epic or feature, or of the item under it ([ADR-0011](../adr/ADR-0011.md)) |

The rest are about the metadata table of an epic, feature or release page, or
about a *brief*, the build instructions for one story. Correct the page the
message names. The rules are in `docs/specs/_structure.md` and
`docs/releases/_structure.md`. An `Active` epic or feature needs a `Start Date`,
and a `New` one has none.

| The message says | Code |
| -- | -- |
| "has no metadata table after its title" | `docs.work-no-metadata` |
| "has unknown key", "repeats key", "out of order", "has no '…'" | `docs.work-unknown-key`, `docs.work-repeated-key`, `docs.work-key-order`, `docs.work-missing-key` |
| "not one of" and the allowed states | `docs.work-invalid-state` |
| "Start Date", "Closed Date", "Finish Date" | `docs.work-dates` |
| "Iteration" | `docs.work-iteration` |
| "Entry criteria" | `docs.work-entry-criteria` |
| "listed more than once", "shares ID" | `docs.work-duplicate-id` |
| "has a feature table with no State column" | `docs.work-no-state-column` |
| "by hand; its derived features table shows it" | `docs.work-feature-table` |
| "lists … as … but … has State" | `docs.work-state-mismatch` |
| "is a brief for …, which is not a story" | `docs.work-brief-unknown` |
| "is a brief for …; delete it" | `docs.work-brief-closed` |

kiln's own repository has one more, `docs.ci-matrix-stale`, for the checks table
in its CI page.

#### `docs-structure`

*Quality check.* It protects the layout of `docs/`: the areas in
`docs/_areas.yml` exist, and every page has a name and a place that people and
kiln can predict. A page with a capital or a space in its name, or a new area
without its two standard pages, usually sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| any message about `_areas.yml` | `docs.areas-manifest` | restore or correct the file; everything else in this table waits for it |
| "/ does not exist" | `docs.missing-area` | create the folder, or remove the area from `docs/_areas.yml` |
| `has no _structure.md` | `docs.missing-structure-md` | add it. If kiln [owns that one](#2-one-owner-per-file-or-per-block), run `task kiln:apply -- --force <path>` |
| "has no index.md" | `docs.missing-index` | add the page |
| "not kebab-case" | `docs.kebab-case` | rename the page: small letters, digits and hyphens |
| "does not match", "is not a range of ten", "belongs in", "a range folder holds only" | `docs.naming` | give the decision record, epic, feature or release the [name and folder](#epic-and-release-folders) the message shows |
| "duplicate ADR numbers", "expected …, found" | `docs.duplicate-number`, `docs.number-gap` | number the decision records 1, 2, 3 and so on, each once |
| "missing or invalid", of a status line | `docs.status` | start the record's `**Status:**` line with `proposed`, `accepted` or `deprecated` |
| "links to", then a name that starts with `_` | `docs.underscore-referenced` | remove the link; pages whose names start with `_` are not on the site |
| "move it to specs/ideas/index.md" | `docs.ideas-moved` | move the file |
| "is not linked from specs/ideas/index.md" | `docs.idea-unlisted` | link the idea there |
| "no instruction file" | `docs.missing-instruction-file` | `task kiln:apply -- --force AGENTS.md` |
| "block does not link both" | `docs.missing-docs-pointer` | the same: kiln's block in `AGENTS.md` was changed |

**In every archetype but `python-lib`,** a package has no docs site of its own:

| The message says | Code | How to fix it |
| -- | -- | -- |
| "package docs sites are python-lib only" | `docs.package-docs-not-allowed` | move the package's docs into the root `docs/` ([ADR-0008](../adr/ADR-0008.md)) |

**Only in a `python-lib`,** each package needs a
[docs site](#package-docs-sites) that makes sense alone:

| The message says | Code | How to fix it |
| -- | -- | -- |
| "is a workspace member not listed" | `docs.package-unlisted` | add the package to `packages` in `config.toml` |
| "no mkdocs.yml", "no docs/index.md", "no docs/guides/" | `docs.package-missing-mkdocs`, `docs.package-missing-index`, `docs.package-missing-guides` | add what is missing |
| "belongs in the root docs" | `docs.package-governance-area` | move the package's `adr`, `specs`, `releases`, `plans` or `runbooks` folder to the root `docs/` |
| "CHANGELOG.md does not exist", "YYYY-MM-DD", "no '## [Unreleased]' heading" | `docs.package-changelog` | keep a `CHANGELOG.md` with `## [Unreleased]`, and `## [x.y.z] - YYYY-MM-DD` for each release |
| "docs/changelog.md does not exist", "does not contain", "nav does not name changelog.md" | `docs.package-changelog-page` | add the page, the line that includes the changelog, or the navigation entry |
| "must be an https:// URL" | `docs.package-urls` | set `Documentation`, `Source`, `Changelog` and `Issues` in `[project.urls]` |
| "is a relative link" | `docs.package-readme-relative-link` | use an absolute URL in the package's README |

#### `docs-site`

*Quality check.* It protects readers of the docs site from dead ends: every link
and heading anchor leads somewhere, and every page can be reached. Renaming or
removing a page or a heading usually sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "broken link to", "links to a page excluded from the site" | `docs.broken-link` | correct the link |
| "broken anchor in" | `docs.broken-anchor` | link to a heading the page has |
| "not reachable from mkdocs.yml nav" | `docs.orphan-page` | `task docs:generate`. If the area lists only its index, or the message comes back, link the page from one that is reachable |
| "nav references missing page" | `docs.nav-missing-page` | `task docs:generate`. In a package's own `mkdocs.yml`, correct the entry |
| "use an absolute URL" | `docs.link-leaves-docs` | link to a file outside `docs/` by its full URL |
| "links outside", with no advice on a URL | `docs.package-link-escapes` | the same: a package's site must build alone |
| "mkdocs.yml is missing" | `docs.missing-config` | `task kiln:apply -- --force mkdocs.yml` |

#### `workspace-ci`

*Quality check, only in a `python-lib`.* It protects CI from a service, such as
a database, that a package's tests need and that CI could not start. You declare
one in the package's `pyproject.toml`, in a
`[tool.workspace-ci.integration.<name>]` table, which `task ci:plan` reads. A
mistake in that table sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "was replaced by" | `workspace-ci.legacy-service` | rename `[tool.workspace-ci.postgres]` or `[tool.workspace-ci.redis]` to `[tool.workspace-ci.integration.<name>]` |
| "needs an image" | `workspace-ci.missing-image` | add `image` |
| "must be a whole number of seconds" | `workspace-ci.bad-health-wait` | set `health-wait` to 1 or more, or leave it out |

#### `nx-version`

*Quality check, only in a `node-lib`.* It keeps your Nx from falling behind the
one kiln's files are written for. A kiln upgrade usually sets it off. kiln does
not run the migration for you, because it edits your own code.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "is below kiln's" | `node.nx-behind` | run the `pnpm exec nx migrate <version>` command in the message, then the migrations it prepares |

#### `release-evidence`

*Quality check, only where `[ci.checks] release-evidence` is on.* It protects
the record of the security checks behind a release: the newest release marked
`shipped` must have its `security.md`. Marking a release as shipped without
writing that page sets it off.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "is shipped but has no security.md" | `docs.release-evidence-missing` | `task release:evidence -- <run-id> <n>`, with the CI run and the release's number |

### Formatting

One formatter owns each type of file, in every archetype where kiln formats that
type. If two tools formatted the same file, each would undo the other's work, so
a file is formatted the same way in a Python repository and in a Node one
([ADR-0021](../adr/ADR-0021.md)). [Formatting](../architecture/formatting.md)
explains how it works and how to exclude a file.

| Type | Tool | Tasks | Archetypes |
| -- | -- | -- | -- |
| Python | ruff | `python:` | the Python archetypes, and the backend of `python-web-app` |
| Markdown | mdformat | `quality:` | every archetype |
| TOML | taplo | `quality:` | every archetype |
| YAML | google-yamlfmt | `quality:` | every archetype |
| TypeScript, HTML, SCSS, JSON | Prettier | `node:` | `node-lib`, and the frontend of `python-web-app` |

- **Where the tasks are.** A language's own formatter stays in that language's
  namespace. Every other type has a formatter that uv installs and a pair of
  internal tasks, `quality:lint:<type>` and `quality:format:<type>`, which
  work on the same list of files. The root `lint` and `format` call the pair.

- **ruff runs in two steps.** `python:format` runs `check --fix` and then
  `format`, because the first edits files that the second must format.
  `python:lint` checks both. They cover `src`, `tests` and the top folder's
  `scripts/`, never a `scripts/` folder inside a package. A repository that
  overrides `python:lint` or `python:format` runs its own command instead.

- **Each tool leaves the others' types alone.** Its ignore file or configuration
  lists the ones it does not own. Prettier could also format Markdown, TOML
  and YAML. So in a `node-lib` or `python-web-app`, kiln writes `.prettierrc`
  and a block in `.prettierignore` that lists `*.md`, `*.toml`, `*.yml` and
  `*.yaml` ([ADR-0012](../adr/ADR-0012.md)).

- **kiln's own YAML is formatted too:** the workflows, `Taskfile.yml`,
  `tasks/*.yml`, `mkdocs.yml` and the composite actions.

- **A file a package manager writes is left out,** such as `pnpm-lock.yaml`. The
  formatter's configuration, `.yamlfmt.yaml`, excludes it, not a kiln check.

- **JSON has a formatter only where Prettier runs.** Elsewhere, if you write
  JSON by hand, add a task of your own through `[tasks] includes`.

**For people changing kiln.** Every file kiln writes must already be clean for
Markdown, TOML and YAML. Otherwise `task format` could change a file kiln owns,
and `kiln doctor` would report that as drift. A test renders every archetype to
prove it, and the fix is always in the template. A new type of file needs a
formatter, a pair of tasks, and an ignore line wherever another tool would touch
it.

## 6. What `kiln doctor --full` adds

An ordinary `kiln doctor` compares kiln's files with what kiln last wrote. It
cannot see that you changed `config.toml` and did not apply it, or that a newer
kiln would write something else. `kiln doctor --full` also renders every file
again and compares, without changing anything. That is all it adds.

**When it runs.** In CI, by default on every run. With
`[ci] doctor_full = "default-branch"` it runs only on a push to the default
branch and when you start the workflow by hand. On your machine, set the task
variable `KILN_DOCTOR_FULL`:

```bash
task kiln:doctor KILN_DOCTOR_FULL=1
```

`task lint` takes the same variable.

**What it reports.** Only a full run gives these findings, and all are errors.
`task kiln:diff` shows the difference before you decide. A seeded file is never
compared.

| The message says | Code | How to fix it |
| -- | -- | -- |
| "by a fresh render" | `artifact.stale` for a file, `block.stale` for a block | `task kiln:apply`, then commit what changed |
| "is conflict against a fresh render" | `artifact.conflict` | kiln would write a file here, and one it never wrote is in the way. Move yours, or let kiln replace it with `task kiln:apply -- --force <path>` |

**When kiln stops before it checks anything.** This can happen without `--full`
too. The message is then not a finding:

- **`config.toml` is missing or not valid.** The message names each wrong key.
  Correct it, or run `task kiln:upgrade` if the message says so. With `--all`,
  below, it is a finding, `config.load`.
- **`core.block-unfenced`**, from an apply or a full run. Your `.importlinter`
  has content but no kiln markers, and kiln cannot add a second
  `[importlinter]` section to it. The message says where to put the markers.
- **`legacy.kiln-state`**, from `kiln apply` and `kiln upgrade`. A
  `.rn-forge/kiln/` or `$RNF_HOME/kiln/` folder belongs to the tool that came
  before kiln. Remove it and run kiln again.

**Reading the report from a script.** `--json` prints the same findings as one
JSON object. You can give it before the command (`kiln --json doctor`) or after
it (`kiln doctor --json`). `--quiet` with `--json` is an error. No `task`
command passes `--json` or `--all`, so both are for a kiln you installed
yourself.

**Several repositories at once.** `kiln doctor --all <paths>` runs the same
checks in each and prints one table, with the errors and warnings of each
repository.

**Where the checks come from.** kiln is made of modules, one for each concern
([ADR-0001](../adr/ADR-0001.md)). Each has its own part of the configuration,
its `kiln new` options, its `artifacts()` (the files it writes) and its checks,
if it needs any. `kiln doctor` puts all their findings in one report.

| Module | Ownership checks | Quality checks |
| -- | -- | -- |
| `core` | [`generated`](#generated) | [`kiln-pin`](#kiln-pin), [`config-comments`](#config-comments) |
| `python` | [`banned-api`](#banned-api) | [`rn-forge-deps`](#rn-forge-deps), [`workspace-ci`](#workspace-ci) |
| `node` | — | [`nx-version`](#nx-version) |
| `docs` | — | [`docs-structure`](#docs-structure), [`docs-generate`](#docs-generate), [`docs-site`](#docs-site), [`release-evidence`](#release-evidence) |
| `tasks` | [`task-layout`](#task-layout) | — |
| `cicd` | [`ci-hooks`](#ci-hooks) | [`ci-entrypoint`](#ci-entrypoint), [`ci-pins`](#ci-pins) |
| `instructions` | — | — |

## 7. The state baseline

To notice an edit to one of its files, kiln must remember what it wrote. It
keeps that record, the *baseline*, in `.rn-forge/kiln/state.json`. The
`generated` check compares your files with it, without rendering anything, so
the check is quick enough to run every time ([ADR-0006](../adr/ADR-0006.md)).
Commit it together with the files it describes, because CI compares the two and
would report drift if only one had changed. Never edit it by hand.

Shortened, it looks like this:

```json
{
  "schema_version": "1",
  "metadata": { "kiln_ref": "…", "migrations": ["…"], "config_hash": "…", "scaffolded": ["…"] },
  "entries": {
    "Taskfile.yml":      { "path": "Taskfile.yml", "kind": "managed", "content_hash": "…" },
    ".gitignore#rn-forge kiln": { "path": ".gitignore", "kind": "block",
                           "begin_marker": "# BEGIN rn-forge kiln",
                           "end_marker": "# END rn-forge kiln",
                           "content_hash": "…" },
    "docs/index.md":     { "path": "docs/index.md", "kind": "seeded" }
  }
}
```

**`entries`** has one entry for each file or block kiln writes, but never one
for `state.json` itself.

- The key is the path, and for a block the path and the block's name.
- `kind` is `managed`, `block` or `seeded`
  ([what they mean](#2-one-owner-per-file-or-per-block)).
- `content_hash` is the SHA-256 of the file, as a hex digest. For a block it
  covers only the text between the markers. For `mkdocs.yml` the navigation is
  emptied first, so that a new page is not drift. A seeded file has none,
  because it is yours to change.

**`metadata`** says how the files came about:

| Key | What it holds |
| -- | -- |
| `kiln_ref` | the `[kiln] ref` the repository was rendered with, or kiln's default branch if it pins none |
| `migrations` | the ID of each *migration*, a step that brings an older repository up to date, that has run or found nothing to do. The ID is its module's name, and the list is sorted |
| `config_hash` | the hash of what `config.toml` held; nothing compares it |
| `scaffolded` | the files `kiln new` wrote that are yours from the start; nothing checks them |

`kiln apply`, `kiln upgrade` and `kiln new` add to `migrations`. A dry run or a
failed apply does not, and `kiln configure` and `kiln generate package` keep the
list as it is. The list is only a record: every migration still looks for its
own work on every apply.

The format is that of the generation engine in `rn-forge-commons`, which writes
the file.

## 8. CI shape

Every repository has one CI workflow, `ci.yml`, whose stages always come in the
same order, and one check to require before a merge, `ci-ok`. Nothing is
released until every required check has passed. kiln writes the workflow and you
commit it. If each kind of repository had its own rules, a fix to one would not
reach the others, and a release could slip past a check that only some of them
had ([ADR-0016](../adr/ADR-0016.md)).

This section holds the rules. [CI](../architecture/ci.md) explains how the jobs
work, what each event runs and
[which checks each archetype has](../architecture/ci.md#checks-by-archetype).

**The stages.** They run in this order, and those from `test` to `suites` side
by side. `plan` picks the packages a change affects, and `suites` runs the tests
you declare for the whole repository. A `python-web-app` also has
`test-frontend`, which runs the frontend's tests:

```text
validate  plan  test  test-frontend  integration  smoke  suites  sonar  release  verify-release  docs  ci-ok
```

- Each stage that does work calls a `task` command, as
  [section 1](#1-one-entrypoint) requires. Only what runs under it differs
  between archetypes, and an archetype leaves out a stage it has no use for.
- Docs, the release and the check that installs it afterwards are stages of
  `ci.yml`, never a workflow of their own.
- No setting removes `validate` or `ci-ok`.
- Setup that several jobs need is in one place, the local action
  `.github/actions/setup`, not copied into each job.

**The standard checks.** Workflow linting and dependency updates are part of
every repository. So are a dependency audit where there is code, and signed
provenance, the statement of where something was built, where there is a
release. The secret scan and the licence check are on by default, and you can
turn them off in [`[ci.checks]`](#cichecks).

- `task lint` checks the workflows with `zizmor --offline` and `actionlint`. It
  also audits the locked dependencies, with `pip-audit` for Python and
  `pnpm audit` for Node.
- The `dependency-review` job fails a pull request that adds a dependency with a
  known vulnerability. It runs after `validate`, with `contents: read`.
  `ci-ok` depends on it, and counts the skipped run on a push as a pass.
- Three more checks in `task lint` read the workflow files. `ci-entrypoint`
  rejects a step in any workflow that calls a tool `task` wraps. In the
  workflows and actions kiln does not manage, `ci-pins` rejects an unpinned
  action and a job without `permissions:`. `ci-hooks` rejects an action or job
  in your configuration whose file is missing or cannot be called.

**Permissions and pinned actions.** An action is code from someone else that
runs with your token. These rules limit what it can do and keep it from changing
unnoticed:

- Every `uses:` that names an outside action is pinned to a commit SHA, with the
  version in a comment after it.
- Every job declares the least `permissions:` it needs.
- Every `actions/checkout` sets `persist-credentials: false`, except in a job
  that pushes with the checkout's token. There are two: `docs` in a
  `python-lib`, which runs `mike deploy --push`, and `release` in a
  `node-lib`, which pushes the tag.
- `attestations: write` is only on the `release` job. `id-token: write` is only
  on the jobs that must prove who they are to another service: `release`,
  `docs`, to deploy to GitHub Pages, and the weekly `scorecard`, if you turn
  it on.

**Updates.** kiln pins the actions in the files it writes, and Dependabot
updates the rest:

- kiln's action SHAs come from `core/pins.toml` in kiln. You get new ones when
  you move `[kiln] ref` and apply. Changing one by hand is
  [drift](#2-one-owner-per-file-or-per-block): `kiln doctor` fails, and
  `kiln apply` refuses until you let it put kiln's SHA back. You do that by
  answering `y` on a terminal, or with `--force <path>` or `--force-all` in a
  script. kiln keeps a backup under `.rn-forge/kiln/backups`.
- Dependabot watches the actions that your workflows and your `[ci.hooks]` use,
  and ignores those kiln pins. It also watches the `uv` dependencies, and
  `npm` where there is a Node workspace. Those pull requests change
  `pyproject.toml`, `package.json` and `pnpm-lock.yaml`, which kiln does not
  manage, so they are not drift.
- `UV_LOCKED: "1"` is set for the whole workflow, so CI uses the committed
  `uv.lock` and never rewrites it.
- The workflow declares `concurrency:` for each ref, so two runs for one branch
  do not overlap.

**The Sonar gate.** Sending an analysis is not the same as passing it, so the
scan sets `sonar.qualitygate.wait=true` and waits for the result, and `release`
depends on it. The `sonar` job is skipped for a pull request from a fork, which
cannot see `SONAR_TOKEN`, and when a job it waits for failed, was cancelled or
timed out, because that job's coverage is missing. A skipped scan counts as
passed, so by itself it stops neither a merge nor a release. The failed job
stops both, and `validate` stays required.
[CI](../architecture/ci.md#when-a-job-is-skipped) lists every case.

**Releases.**

- A release runs only on the default branch, `main`, never on a pull request,
  and only for a package whose checks have all passed. A
  [trial upload to TestPyPI](#publishing-to-pypi) is the one exception to the
  branch rule.
- You raise the version in a pull request, never at release time
  ([how](../architecture/ci.md#versions-in-the-pull-request)). CI never
  commits.
- The published GitHub release is the record of what shipped, not the tag. A tag
  without one counts as unfinished, so a rerun picks up from it. This is also
  why a `node-lib` can push its tag before it publishes. If the tag were the
  record, a failure after tagging could never be repaired.
- `release` attests what it ships before it publishes, with `actions/attest`.
  That covers each distribution and its SBOM, the list of what it contains.
  The SBOM is a CycloneDX file, `*.cdx.json`, and lists runtime dependencies
  only.
- A release carries those files and nothing else: the wheels, the sdists and
  their `*.cdx.json` in a Python repository, where `task build` writes the
  SBOM, and the tarballs and their `*.cdx.json` in a `node-lib`.

**The planner.** `kiln-devops` is the program that decides what CI tests and
releases ([ADR-0017](../adr/ADR-0017.md)). It imports only the standard library
and `packaging`, no framework and nothing else from `rn_forge`, and no other
kiln code imports it. It always fails in the same way:

- It exits with 2 for bad input or usage, and with 1 when a check found a
  problem. If a tool it runs fails, such as a test, a scan, `gh` or `git`, it
  passes on that tool's exit status.
- Each of its messages on stderr starts with `kiln-devops: `, after `::error::`
  where GitHub should show it on the run.

**Only in a `python-lib`.** `release` publishes the changed packages one by one,
in dependency order ([ADR-0014](../adr/ADR-0014.md)). Attesting comes between
building and publishing, so there are two commands, `ci:release:build` and
`ci:release:publish`. The package's `CHANGELOG.md` section is its release notes,
and its release is never marked "Latest", because no one package's release is
the latest of the whole repository.
[CI](../architecture/ci.md#python-lib-event-by-event) goes through each event.

**Only in a `node-lib`** ([ADR-0015](../adr/ADR-0015.md)):

- `validate` runs `task ci:validate`: the checks that do not use Nx, among them
  Prettier's layout check, the dependency audit and, when it is on, the
  licence check, and your own `[tasks.extra_refs]`. Nx's lint, test and build
  run on the projects the change affects, in `test-local` on a GitHub runner
  or `test-cloud` on Nx Cloud's machines. On your machine `task validate`
  still runs everything.
- CI may call two Nx Cloud commands directly, `nx start-ci-run` and `nx fix-ci`.
  The first runs before anything is installed, when a task would find no `nx`
  to call. There is no other exception to the rule about `task`.
- `release` pushes the tag with the token of a GitHub App. It publishes the
  GitHub release last, once everything before it has worked. It publishes to
  npm only with `[ci] release = "npm"`.
- `release_group` under `[archetype]` decides whether the libraries release
  together, as `v<version>`, or each alone, as `<project>-v<version>`.

[CI](../architecture/ci.md#node-lib) explains how to choose between `test-local`
and `test-cloud`, and what a release does step by step.

### Publishing to PyPI

This applies only to a `python-lib` with `[ci] release = "pypi"`. CI then does
everything [`tag-exists`](#ci) does, but uploads each package to PyPI first. A
published GitHub release therefore means that the version is on PyPI.

- The upload is `uv publish --trusted-publishing always`, so there is no PyPI
  token to store. It includes a PEP 740 attestation, a `*.publish.attestation`
  file that `ci:release:sign` writes for each wheel and sdist. A version PyPI
  already has is not uploaded again.
- `verify-release` installs `name==version` from PyPI. It tries up to ten times,
  because a new version takes a while to appear.
- To try an upload, start the workflow by hand with `testpypi` set. It uploads
  each package to test.pypi.org, unless that already has the version, and
  creates no tag and no GitHub release.

kiln cannot do the setup for you. Once per repository:

1. Create two GitHub environments: `pypi` for releases, with `main` as its
   deployment branch, and `testpypi` for trial uploads.
1. On pypi.org and on test.pypi.org, add a trusted publisher for each package.
   Name the workflow `ci.yml` and the environment. Do not name `_release.yml`,
   because PyPI rejects an upload from a called workflow.

### A long-lived working branch

`ci.yml` runs only for pushes to `main` and pull requests into it, so a branch
you work on for weeks would get no CI. Open a **draft pull request** from it
into `main`:

- Open it with the branch, keep it a draft until the work is ready to land, and
  close it when the work reaches `main`.
- CI and Sonar then run on every push to the branch, with no extra run.
- The full check, `KILN_DOCTOR_FULL`, follows `[ci] doctor_full`. With
  `default-branch` it does not run here, because this is not a push to the
  default branch.
- Dependabot still opens its pull requests against `main`, so the branch does
  not get them. Update its dependencies yourself, or take them in when you
  make the release branch ([Releasing](../runbooks/releasing.md)).

### The releasing runbook

How to release follows from the pipeline kiln generates, so kiln also writes the
page that explains it, `docs/runbooks/releasing.md`. A copy that each repository
kept by hand would go stale whenever the pipeline changed
([ADR-0023](../adr/ADR-0023.md)).

- kiln owns the whole page, and `task lint` fails if you edit it. It exists only
  where kiln generates a release. kiln writes it for the archetype and the
  `[ci]` release settings. With `release-evidence` on, it includes the step
  for the evidence page, `security.md`, which records how a release's security
  checks went.
- Your own release steps, those that depend on your registry, dependencies or
  history, go in `docs/runbooks/releasing-repo.md`. kiln creates that page
  once and never rewrites it, and the managed page links to it.
- If a general step is wrong or missing, fix it in kiln. In kiln, the page
  changes in the same commit as what it describes: `_release.yml`,
  `_verify-release.yml`, the `version` verb or the evidence page.

## 9. Configuration

You tell kiln what your repository is in one file, `.rn-forge/kiln/config.toml`.
It is the only file you write by hand for kiln ([ADR-0004](../adr/ADR-0004.md)).
It must state the file's format, a name, an owner and an archetype. State the
version of kiln too: without `[kiln]`, `kiln doctor` warns, and the repository
follows a branch of kiln that moves. This is all a `python-web-app` needs:

```toml
schema_version = 1

[repository]
name = "my-app"
owner = "my-org"
archetype = "python-web-app"

[kiln]
ref = "0123456789abcdef0123456789abcdef01234567"
```

Three archetypes need more, and `kiln new` writes it for them. The program in a
`python-app` or `python-tool` needs `name` under [`[cli]`](#cli-and-lifecycle),
and a `python-tool` also `product` under `[lifecycle]`, such as
`"my_tool.product:PRODUCT"`. A `docs-site` needs `sonar = false` under `[ci]`.

To change something, edit the file and run `task kiln:apply`. The keys are
strict:

- kiln checks the file every time it reads it. An unknown key is an error, and
  so is a value of the wrong type, such as `port = "8080"`. kiln names every
  key that breaks the schema, by its dotted path, and not only the first.
- A few rules depend on what kiln would write, so `kiln apply` reports them and
  not the first read. The tables below say which.
- Under `.rn-forge/`, only `kiln/` is kiln's. Other folders there belong to
  other tools.

### A full example

This is a `python-tool` with most of its keys set. The commented lines are
optional, or for other archetypes.

```toml
schema_version = 1

[repository]
name = "my-tool"
owner = "my-org"            # the GitHub owner; required, no default
archetype = "python-tool"  # python-app | python-tool | python-lib
                           # python-web-api | python-web-app
                           # node-lib | docs-site
description = "What this repository is."

[kiln]
ref = "0123456789abcdef0123456789abcdef01234567"  # the commit of kiln this repository runs
track = "v0.1.0"           # the release tag or branch it was taken from

[docs]
site_dir = ".docs-site"
port = 8080                # the port of `task docs:serve`
work = true                # false turns the work items off (section 2)

# [docs.mkdocs]            # additions to the mkdocs.yml kiln writes
# extra_css = ["stylesheets/extra.css"]

[ci]
sonar = true
sonar_exclusions = []      # paths Sonar skips
sonar_coverage_exclusions = []
                           # paths Sonar counts but does not expect to have coverage
release = "tag-exists"     # tag-exists | pypi | nx-dispatch | npm | none
                           # the archetype limits the choice
doctor_full = "every-run"  # every-run | default-branch

[ci.hooks]
setup = ["./.github/actions/setup-node"]
                           # your own actions, run at the end of kiln's setup action

[[ci.jobs]]                # a job of your own, which calls your workflow after validate
name = "golden-render"
uses = "./.github/workflows/golden-render.yml"
events = ["pull_request"]
contents = "read"          # read | write
required = true            # a failure stops the release and the merge
scoped = false             # true skips the job on a change only to documentation
after_checks = false       # true waits for all of kiln's checks, for a job that publishes

[ci.checks]
licenses = true            # or a table: { deny = ["GPL-*"], ignore = ["some-package"] }
secret-scan = true
scorecard = false
umbrella-release = false
release-evidence = false

# [[ci.checks.pip-audit.ignore]]   # a vulnerability the audit accepts
# id = "PYSEC-0000-0000"
# reason = "not reachable: we never parse untrusted input with it"

[tasks]
includes = [{ namespace = "self", taskfile = "tasks/self.yml" }]

[tasks.extra_refs]
lint = ["self:check:dist"]

[tasks.command_overrides]
"python:test" = "uv run pytest -q -p no:randomly"

[archetype]                      # the keys below, by archetype
# python-app, python-tool:
# module = "rn_forge.agentkit"
# packages = ["packages/my-parser"]
# modules = { "packages/my-parser" = "my_org.parser" }
# raw_imports = ["src/my_tool/adapters/process.py"]
#
# python-lib:
# packages = ["packages/rn-forge-commons", "packages/rn-forge-django"]
# modules = { "packages/rn-forge-commons" = "rn_forge.commons" }
# raw_imports = []
# import_contracts = "own"       # kiln | own
#
# python-web-api, and python-web-app:
# packages = []
# modules = {}
# raw_imports = []
# backend = "fastapi"            # fastapi (shipped) | django (untested)
# api_dir = "apps/api"
# api_port = 8000
#
# python-web-app only:
# frontend = "angular"           # angular (shipped) | react | svelte (untested)
# web_dir = "apps/web"
# web_port = 4200
#
# node-lib:
# release_group = "fixed"        # fixed | independent

[cli]                            # the command line; read by rn-forge-cli
name = "my-tool"
help = "What this tool does."
distribution = "my-tool"
# extend = "my_tool.cli:root"          # options on the root command; also on a [[cli.commands]] entry

[lifecycle]                      # python-tool only; read by rn-forge-tooling
product = "my_tool.product:PRODUCT"
# extend = "my_tool.cli:self_group"    # options on `self`, run before any verb

# [lifecycle.commands.install]
# extend = "my_tool.lifecycle:install" # options added to `self install`
# [lifecycle.commands.repair]
# target = "my_tool.lifecycle:repair"  # adds `self repair`
```

### Every key

"Required" means that kiln refuses the file without it. A change to any of them
takes effect at the next `task kiln:apply`, unless the table says otherwise.

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `schema_version` | a whole number | required | The version of this file's format, currently 1. `kiln upgrade` raises it, so do not edit it by hand. |

#### `[repository]`

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `name` | text | required | The repository's name, which also names its package. If you change it, the files kiln generates follow, but the files it wrote once keep the old name, such as `[project] name` in `pyproject.toml` and `<name>.code-workspace`. |
| `owner` | text | required | The GitHub user or organisation. It is part of every full URL kiln writes, for the docs site and for each published package, and it is the Sonar organisation. |
| `archetype` | a shipped name in [the catalogue](#archetype-catalogue) | required | The kind of repository. Changing it changes most generated files, but kiln does not move your code. |
| `description` | text | `<name> — architecture, guides, and API reference.` | One sentence about the repository, used as `site_description` in `mkdocs.yml`. |

#### `[kiln]`

The table is optional, so that kiln's own repository can leave it out. In any
other repository `kiln doctor` warns when it is missing (`kiln.pin-missing`).

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `ref` | a full 40-character commit SHA, or a release tag `v<x.y.z>` | required in this table | The kiln this repository runs, on your machine and in CI. kiln refuses a branch name, because a branch moves. Move the ref with `task kiln:pin` or `task kiln:upgrade`, which turn a branch or tag into its commit. |
| `track` | a branch or a release tag | none | Where the commit came from. `task kiln:upgrade` follows it when you give no ref. It is allowed only when `ref` is a SHA. |

#### `[docs]`

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `site_dir` | a path | `".docs-site"` | Where MkDocs builds the site. git ignores the folder and `task clean` removes it. |
| `port` | 1 to 65535 | `8080` | The port of `task docs:serve`, on 127.0.0.1. |
| `work` | `true`, `false` | `true` | Whether kiln manages epics, stories and releases as pages ([the work-item switch](#the-work-item-switch)). |

#### `[docs.mkdocs]`

These keys add to the `mkdocs.yml` that kiln writes, which you cannot edit. None
is set by default. The navigation is not here, because it comes from
`docs/_areas.yml`.

| Key | Accepts | What it does |
| -- | -- | -- |
| `plugins` | a list of names or tables | Adds plugins after kiln's own. |
| `markdown_extensions` | a list of names or tables | Adds Markdown extensions after kiln's own. |
| `theme` | a table | Adds keys under `theme:`. kiln refuses `name`, `features` and `palette`, because it sets them. |
| `extra` | a table | Becomes `extra:`. |
| `extra_css` | a list of paths | Becomes `extra_css:`. |
| `extra_javascript` | a list of paths or tables | Becomes `extra_javascript:`. |

#### `[ci]`

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `sonar` | `true`, `false` | `true` | Whether CI runs a Sonar analysis. `false` removes the job and `sonar-project.properties`, and is the only value for a `docs-site`. |
| `sonar_exclusions` | a list of paths | `[]` | Paths Sonar skips, added to those the archetype already excludes. An entry may not be empty or hold a comma or a line break. |
| `sonar_coverage_exclusions` | a list of paths, with the same limits | `[]` | Paths Sonar counts but does not expect to have coverage. |
| `release` | a release mode, below | by archetype | How CI publishes a release, if at all. |
| `doctor_full` | `"every-run"`, `"default-branch"` | `"every-run"` | When CI runs [`kiln doctor --full`](#6-what-kiln-doctor-full-adds): on every run, or only on a push to the default branch and when you start CI by hand. |

The archetype decides which *release modes* you can choose, and kiln refuses any
other:

| `release` | Allowed in | What CI does |
| -- | -- | -- |
| `"tag-exists"` | the Python archetypes, as their default | Creates a GitHub release and its tag when the version has none yet. |
| `"pypi"` | `python-lib` | The same, after [uploading to PyPI](#publishing-to-pypi). |
| `"nx-dispatch"` | `node-lib`, as its default | Tags the version and creates a GitHub release. |
| `"npm"` | `node-lib` | The same, and publishes to npm by trusted publishing. |
| `"none"` | every archetype; the only choice for a `docs-site` | Nothing. There is no `release` or `verify-release` job. |

#### `[ci.hooks]`

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `setup` | a list of `./.github/actions/<name>` | `[]` | Your own local actions. kiln's setup action runs them last, so every job that uses it gets them. A name has only lower-case letters, digits and hyphens. You may not repeat one or name kiln's own `setup`. |

#### `[[ci.jobs]]`

Each entry adds a job that calls a workflow of yours after `validate`, or after
all of kiln's checks when `after_checks` is on.

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `name` | a kebab-case name | required | The job's name. It must be unique, and not the name of a job kiln generates. |
| `uses` | `./.github/workflows/<file>.yml` | required | The workflow to call. It may not be `ci.yml`. The `ci-hooks` check also reports a file that is missing, that has no `workflow_call` trigger, or that is one of kiln's own `_<stage>.yml` files. |
| `events` | one or more of `"pull_request"`, `"push"`, `"workflow_dispatch"` | all three | The events the job runs on. |
| `contents` | `"read"`, `"write"` | `"read"` | The job's `contents` permission. Use `"write"` for a job that creates releases. |
| `required` | `true`, `false` | `true` | Whether a failure of the job stops the release and, once you have [made `ci-ok` a required check](../runbooks/releasing.md#one-time-setup) on GitHub, the merge. |
| `scoped` | `true`, `false` | `false` | Whether a change only to documentation skips the job. `kiln apply` refuses `true` in a `docs-site`. |
| `after_checks` | `true`, `false` | `false` | Whether the job starts only once every check kiln generates has finished and none failed or was cancelled (a skipped one counts as passed). Use it for a job that publishes, so that no version is out before the secret scan fails. It does not wait for your other declared jobs, and a job that also runs your tests starts later. |

#### `[ci.checks]`

You can switch only these checks. kiln refuses the name of any other, because it
is always on or follows from the repository.

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `licenses` | `true`, `false`, or a table | `true` | Fails on a dependency with a denied licence. |
| `licenses.deny` | a list of licences; `*` matches any text | `["GPL", "GPL-*", "AGPL", "AGPL-*", "UNKNOWN"]` | The licences to refuse. Your list replaces the default one. |
| `licenses.ignore` | a list of package names | `[]` | Packages the licence check skips. |
| `secret-scan` | `true`, `false` | `true` | Searches the git history for leaked secrets. |
| `scorecard` | `true`, `false` | `false` | Runs OpenSSF Scorecard every week. For public repositories only. |
| `umbrella-release` | `true`, `false` | `false` | Creates one GitHub release for the newest release page, under `docs/releases/`, whose status is `shipped`. |
| `release-evidence` | `true`, `false` | `false` | Records the result of each security check behind a release. |
| `pip-audit.ignore` | a list of tables, each with `id` and `reason` | `[]` | Vulnerabilities that `pip-audit` accepts. It is always on, so it takes this table and never `true` or `false`. For `pnpm audit`, use pnpm's own list, `auditConfig.ignoreGhsas` in `pnpm-workspace.yaml`. |

- In `pip-audit.ignore` both keys are required. `id` is the advisory's ID
  (`PYSEC-…`, `GHSA-…` or `CVE-…`), and you may list each one once. `reason`
  says why you accept it, and may not be empty. There is no expiry date: an
  entry holds until you remove it.
- `kiln apply` refuses `umbrella-release` and `release-evidence` with
  `[ci] release = "none"` or `[docs] work = false`, because they need a
  release and its page.

[CI](../architecture/ci.md#cichecks) says more about what each one does.

#### `[tasks]`

[Extending the surface](../architecture/tasks.md#extending-the-surface) has an
example of each.

| Key | Accepts | Default | What it does |
| -- | -- | -- | -- |
| `includes` | a list of tables, each with `namespace` and `taskfile` | `[]` | Connects task files of your own. `namespace` is the name before the colon and may not be one kiln generates, such as `python` or `ci`. `taskfile` is the path from the repository root. kiln creates the file if it is missing. |
| `extra_refs` | a table: a root verb, and the list of tasks it also calls | `{}` | Adds your tasks to a root verb. The key is a root verb your archetype has, and never `dev`. kiln refuses any other. Each task is a root verb, or is in a namespace that kiln generates or that you include. |
| `command_overrides` | a table: a task, and its new command | `{}` | Replaces the shell line of one task. `kiln apply` refuses a task you cannot override and lists those you can. |

#### `[archetype]`

What this table accepts depends on the archetype, and kiln refuses a key that
yours does not have. A `docs-site` has none.

| Key | Archetypes | Accepts | Default | What it does |
| -- | -- | -- | -- | -- |
| `packages` | the Python archetypes | a list of folders | `[]` | The packages in the workspace. Add one with `kiln generate package`, which also creates its files. In a `python-lib` they are what you publish. In the others they are internal and never published, and the root package or the API depends on each. There an entry must be `packages/<kebab-name>`. |
| `modules` | the Python archetypes | a table: an entry of `packages`, and a dotted module | `{}` | The import name of a package, where it is not the folder's name with `-` as `_`. |
| `raw_imports` | the Python archetypes | a list of file patterns | `[]` | Files that may import [a module that pykit, rn-forge's shared Python libraries, replaces](#4-the-import-boundary). |
| `module` | `python-app`, `python-tool` | a dotted module | the repository's name with `-` as `_` | The import name of the main package. |
| `import_contracts` | `python-lib` | `"kiln"`, `"own"` | `"kiln"` | Who writes [the import contracts](#4-the-import-boundary). With `"own"`, kiln's block holds only the list of root packages. |
| `backend` | `python-web-api`, `python-web-app` | `"fastapi"`, `"django"` | `"fastapi"` | The API framework. |
| `api_dir` | `python-web-api`, `python-web-app` | a path not in `packages` | `"apps/api"` | The API's folder. Changing it does not move your code. |
| `api_port` | `python-web-api`, `python-web-app` | 1 to 65535 | `8000` | The port of the API's dev server. |
| `frontend` | `python-web-app` | `"angular"`, `"react"`, `"svelte"` | `"angular"` | The frontend framework. |
| `web_dir` | `python-web-app` | a path | `"apps/web"` | The frontend's folder. Changing it does not move your code. |
| `web_port` | `python-web-app` | 1 to 65535, but not `api_port` | `4200` | The port of the frontend's dev server. |
| `release_group` | `node-lib` | `"fixed"`, `"independent"` | `"fixed"` | Whether the libraries [release together or each alone](#8-ci-shape). `kiln new` also writes it into `nx.json`, which is yours, so if you change it later you edit that file by hand. |

#### `[cli]` and `[lifecycle]`

These two tables describe your own program's command line. Two rn-forge
libraries read them, `rn-forge-cli` and `rn-forge-tooling`, and they refuse a
bad entry and name the key. kiln does not check what is inside.

| Key | What it does |
| -- | -- |
| `[cli] name`, `help`, `distribution` | The program's name, its help text, and the installed package whose version `--version` prints. |
| `[[cli.commands]]` | One command: its `name`, and as `target` the function that runs it. |
| `[lifecycle] product` | For a `python-tool`, the object that describes how it installs itself. |
| `extend` | A function that adds options. Use it in `[cli]`, `[lifecycle]`, a `[[cli.commands]]` entry or `[lifecycle.commands.<name>]`. |
| `[lifecycle.commands.<name>] target` | Adds a command of your own under `self`. |

- In a `python-tool`, kiln copies both tables into the package's `cli.toml` as
  you wrote them. A `python-app` reads `[cli]` from `config.toml` itself.

### Shipped and untested choices

kiln accepts some values that nobody has used yet. It marks those `untested`: an
archetype that no repository uses, or a flag value that no repository uses or
that has no golden repository, one kiln generates to prove that it works.

| Choice | Shipped | `untested` |
| -- | -- | -- |
| archetype | `python-app`, `python-tool`, `python-lib`, `python-web-app`, `node-lib`, `docs-site` | `python-web-api` |
| `backend` | `fastapi` | `django`, which has no starter code |
| `frontend` | `angular` | `react`, `svelte`, which `kiln new` refuses |

`kiln new` refuses an untested archetype, backend or frontend unless you also
pass `--allow-untested`, whether a flag or the file you give with `--config`
names it. A flag wins over the file, so only the value that would be used
counts.

`kiln new` also refuses `react` and `svelte`, with or without that option,
because kiln has nothing that creates their workspace. A repository that already
has one of them still applies and upgrades.

**What the flags may choose.** `--backend` and `--frontend` set the keys of the
same name under `[archetype]`. They choose a library, never the shape of the
repository ([ADR-0005](../adr/ADR-0005.md)). The archetype alone decides the
toolchain and which parts exist. A separate frontend package is what makes a
`python-web-app` different from a `python-web-api`, and its workspace is Nx,
managed by pnpm, in the layout Nx documents.

- kiln refuses a backend or frontend where the archetype has no such part, and
  any value not in the table. You cannot turn a web app into an API with
  `frontend = "none"`.
- There is no `framework`, `web_runner`, `stack` or `runtime` key.
- Another ecosystem, such as Java, would need new archetypes. None is planned.

### The command set

The root commands act on a repository, and the ones under `self` on the kiln
installed on your machine ([ADR-0022](../adr/ADR-0022.md)):

```text
kiln       new  apply  upgrade  configure  diff  doctor  generate docs  generate package  prompt
kiln self  install  upgrade  uninstall  cleanup  status  doctor
```

- `kiln --version` prints the version.
- `kiln diff` takes the files to show, or none for all of them. It also shows
  the files and blocks an apply would delete or remove, and a
  `.python-version` that an apply would raise or write.
  `kiln diff --old <path>` compares with another checkout instead, and takes
  no files.
- `kiln upgrade --pin-only` moves only the pin.
- `kiln upgrade --pin-and-apply`, which `task kiln:pin` runs, moves the pin and
  then applies with the kiln at that pin. If the apply fails or is
  interrupted, `config.toml` goes back to what it was. It takes no
  `--pin-only`, `--show` or `--force`.
- Without either option, the kiln you are moving to does the upgrade, through a
  hidden command, `repo-upgrade`, whose name and options stay stable.
- Whatever a command asks you, you can also give as a flag or a `config.toml`
  key. Without a terminal, a missing value is an error that names the flag.

### A sparse configuration

If the file listed every default as though you had chosen it, a better default
in a newer kiln would never reach you. So only your own choices are active keys.
kiln writes every other key commented out, with its description and the default
of the kiln you run, and that default changes when kiln's does.

- `kiln new` makes active only the values that differ from the defaults.
- A key you set by hand stays active, even if it equals the default.
- For a key whose default depends on others, such as `ci.release`, the comment
  shows the value it works out to.

| Command | Reads | Writes to `config.toml` |
| -- | -- | -- |
| `kiln apply` | only the committed file | the comments and commented defaults, never a key you set |
| `kiln doctor`, `kiln diff` | only the committed file | nothing |
| `kiln upgrade [REF]` (`task kiln:upgrade`) | the committed file, with the newer kiln's schema and defaults | the pin, the new `schema_version` and the newer comments; the same keys stay active |

After that, `kiln upgrade` applies, formats and validates. If a step fails, it
restores the previous pin, files and locks. Only `--force` keeps an upgrade
whose setup, formatting or validation failed. Because a restore loses any edit
made meanwhile to a file kiln wrote, `kiln upgrade` warns you, before it changes
anything, not to edit the repository until it finishes.

`kiln --json upgrade` runs the kiln at the new pin with `--json` too, and
standard output is then one JSON object, the list of changed files. The output
of the repository's checks, the reason for a failure and the command that
restores leftover changes go to standard error.

**Starting from a file.** `kiln new --config <path>` takes a local `config.toml`
as the repository's first choices, and does not record where they came from.
Flags win over the file. A list is replaced, never merged, so whichever sets a
list last sets all of it. The file may name the archetype, as
`[repository] archetype`, and on a terminal `kiln new` asks only for what
neither the file nor a flag gives.

For a `python-app` or `python-tool`, your file may give the program a name and
help of its own in `[cli]`. kiln keeps both, and the program runs under that
name. A `python-tool` also installs under it, while its package and repository
URL keep the repository's name.

kiln refuses three other keys with `new.config-later` when they differ from what
it creates, because they would name code or a package that the new repository
does not have yet: `[cli] distribution`, `[cli] commands` and, for a
`python-tool`, `[lifecycle] product`. Leave them out, and set them after kiln
has created the repository.

**Being asked.** `kiln configure [PREFIX]` asks for keys one by one on a
terminal, shows what would change and applies it. A prefix such as `ci` limits
the questions. It asks only for keys with a simple value or a list of them, so
you edit the tables by hand, and it leaves out `schema_version`, the
repository's name, `[kiln]`, `[cli]` and `[lifecycle]`.

**Files from another version.** kiln refuses a `config.toml` whose
`schema_version` is newer than it understands, and says which version the file
needs. If the version is older but the file is still valid, kiln reads it and
tells you to run `task kiln:upgrade`.

## 10. kiln's architecture baseline

The rest of this standard is about what surrounds your code. The *architecture
baseline* is about the code itself: a few design decisions, such as where a
program may read a file or call a service, that hold whatever the product does.
They are for the person or agent who writes a repository's Python product, so
that the first feature starts from a stated design. kiln writes those that fit
your repository into `docs/adr/kiln/`, and each one binds until your repository
records a decision to depart from it ([ADR-0010](../adr/ADR-0010.md)).

| Record | What it decides | Applies to |
| -- | -- | -- |
| ARCH-0001 | Dependencies point inward, and I/O lives at the edges | `python-app`, `python-tool`, and the API of a `python-web-api` or `python-web-app` |
| ARCH-0002 | Errors, settings and logs each cross one boundary | the same |
| ARCH-0003 | A library's surface is explicit, and importing it does nothing else | `python-lib` |
| ARCH-0004 | HTTP is an adapter at the edge | `python-web-api` and `python-web-app`, with `backend = "fastapi"` |
| ARCH-0005 | The API schema is the contract between backend and frontend | `python-web-app`, with `backend = "fastapi"` |
| ARCH-0006 | Commands are a package, with one module per command or group | any repository with a `[cli]` table, except a `python-lib` |

A `node-lib` or `docs-site` has no Python product, so it normally gets none.

**Departing from a record.** kiln owns these files, so do not edit one:
`task lint` would report it. Write a decision record of your own in `docs/adr/`.
Name the record, the part you replace and why. If a record is wrong for every
repository, change it in kiln.

**Citing a record.** Its ID is the same in every repository. kiln never
renumbers one or uses it again.

**What is checked.** Part of the baseline is enforced by contracts in
`.importlinter`. The one for ARCH-0001, `dependencies-point-inward`, is in every
repository with one main Python package, so not in a `python-lib`, `node-lib` or
`docs-site`.
[The architecture baseline](../architecture/generator.md#the-architecture-baseline)
describes the others and what is left to review.

If you depart from a record that has a contract, `task lint` fails. You cannot
exempt a single import, because the contract is in kiln's block. You can only
stop running the whole contract: override `python:lint:imports` under
[`[tasks.command_overrides]`](#tasks) with `uv run lint-imports` and a
`--contract <id>` for each one to keep. A contract kiln adds later then does not
run until you list it.
