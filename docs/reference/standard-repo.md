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
code has all eleven, and a `docs-site` has seven, listed near the end of this
section:

```text
setup  sync  validate  lint  format  typecheck  test  test:coverage  build  clean  version
```

`validate` is the *gate*, the checks that must pass before work moves on. In a
repository with code it calls `lint`, `typecheck`, `test` and `docs:build`.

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

**The other public tasks.** Every repository has three for its docs:

```text
docs:build  docs:serve  docs:generate
```

The rest depend on the repository:

| Task | Where it exists |
| -- | -- |
| `kiln:diff`, `kiln:apply` | everywhere |
| `kiln:pin`, `kiln:upgrade` | every repository kiln generates, but not kiln's own |
| `sonar:local` | where `[ci] sonar` is on |
| `release:evidence` | where `[ci.checks] release-evidence`, which records the security checks behind each release, is on |
| `api:dev` | `python-web-api`, `python-web-app` |
| `api:migrate` | the same two, with the Django backend |
| `web:dev` | `python-web-app` |
| `web:client` | `python-web-app`, with the FastAPI backend |
| `dev` | `python-web-app`, as a twelfth root verb |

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
| `[tasks.extra_refs]` | adds calls to one of the eleven root verbs. They run after kiln's own calls, except on `clean`, where they run first, while the tools are still installed |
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
([ADR-0025](../adr/ADR-0025.md)). kiln leaves out `typecheck`, `test`,
`test:coverage` and `version`. `build` runs `docs:build`, and `validate` runs
`lint` and `docs:build`.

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
| `Taskfile.yml`, `tasks/workspace.yml`, `tasks/quality.yml`, `tasks/python.yml`, `tasks/kiln.yml`, `tasks/docs.yml`, `tasks/ci.yml` | kiln | managed |
| `tasks/api.yml` (the web archetypes), `tasks/web.yml` (`python-web-app`), `tasks/node.yml` (`python-web-app`, `node-lib`), `tasks/sonar.yml` and `tasks/release.yml` (where Sonar or `release-evidence` is on) | kiln | managed |
| `tasks/self.yml`, and any file `[tasks] includes` names | you | seeded |
| `.github/workflows/ci.yml` and the `_<stage>.yml` workflows it calls; `.github/workflows/scorecard.yml` (where that check is on); `.github/dependabot.yml`; `.github/actions/setup`; `sonar-project.properties`; `.nx/workflows/agents.yaml` (`node-lib`) | kiln | managed |
| `.editorconfig`; `.prettierrc` (`python-web-app`, `node-lib`) | kiln | managed |
| `.gitignore`; `.prettierignore` (`python-web-app`, `node-lib`) | you; kiln owns the `# BEGIN rn-forge kiln` block | block |
| `.importlinter` (the Python archetypes) | you; kiln owns its block, which holds the import contracts | block |
| `.mdformat.toml`, `.taplo.toml`, `.yamlfmt.yaml`; `openapi-ts.config.ts` (`python-web-app` with FastAPI) | you | seeded |
| `<repo-name>.code-workspace` | you; it starts with one relative folder, `{ "path": "." }` | seeded |
| `pyproject.toml` | you, except a few keys described below | scaffolded |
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
      test glob and of each `raw_imports` file, and the
      `flake8-tidy-imports.banned-api` table. The `banned-api` check compares
      them. [Section 4](#4-the-import-boundary) says what they do.
    - `target-version`, in a Python repository whose root is a workspace with no
      package of its own ([why](#where-the-version-lives)).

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
   `.goldens/<ref>/`. Each of these repositories is a *cell*.
   `task self:golden:validate` then runs `task setup && task validate`,
   `actionlint` and a strict MkDocs build in each cell.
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
| `python-lib` | `rn-forge-commons`, in each published package | `rn-forge-commons`, `rn-forge-tooling` | the `docs` group adds `mkdocs-monorepo-plugin` |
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
`[tool.ruff] target-version` there instead.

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

Tests are exempt. If one of your files must import a replaced module, such as
the one place that starts processes, list it under `raw_imports` in the
`[archetype]` table. In pykit's own workspace, each package that ships a map is
exempt in its own source directory.

## 5. What `task validate` proves

`task validate` is the gate: the checks that must pass before work moves on. In
a repository with code it runs `lint`, `typecheck`, `test` and `docs:build`, and
in a `docs-site` only `lint` and `docs:build`. Part of `lint` is `kiln doctor`,
kiln's own checks on the files it owns and on the rules this page sets for
yours.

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
| `python:lint` | ruff finds no fault in `src` and `tests`, and the files there are formatted | `task format`, then correct what is left |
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
`pyproject.toml` to a fixed one and run `task sync`, which locks it again. No
`task` command upgrades one you do not declare. If you cannot take a fixed
version, you can accept the vulnerability, with a reason, under
[`[[ci.checks.pip-audit.ignore]]`](#9-configuration).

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

`task lint` runs `kiln doctor` once, as the internal task `kiln:doctor`. It runs
every check, even after one has failed, and prints a line for each thing it
found, a *finding*:

```text
.github/workflows/mine.yml:8:  step invokes `uv` directly — use `task` instead
```

The line gives the file and what is wrong, but not the check's name. So the
tables below quote words from each message for you to search for. A message may
wrap in your terminal, so search for two or three words. Where a message tells
you to run `kiln apply`, run `task kiln:apply`. Run it after any change to
`config.toml` too.

Each finding also has a *code*, a fixed name such as `ci.entrypoint`, which
`kiln doctor --json` prints with its severity. Every finding is an error and
fails the gate, except three: `kiln.pin-missing` and `deps.replaced` are
warnings, and `kiln.release` is information. The printed line does not say which
kind it is.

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
| "is malformed" | `artifact.drift` | the markers around kiln's part are damaged; the same |
| "is missing" | `artifact.missing` | `task kiln:apply -- --force <path>` |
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
task or a task file without changing `config.toml` usually sets it off. It
reports nothing if `[tasks] includes` is empty.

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
`docs/releases/_structure.md`.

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
  `python:lint` checks both.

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
task lint KILN_DOCTOR_FULL=1
```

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

Every archetype's CI follows one contract: the same triggers, gating, change
plan, Sonar gate, default-branch-only release and `ci-ok`, whatever the stack,
planned by `kiln-devops` ([ADR-0016](../adr/ADR-0016.md),
[ADR-0017](../adr/ADR-0017.md)). Only what runs under each `task` differs.

`kiln-devops` fails one way: it exits 2 for bad input or usage and 1 when a
check found a problem, and each message on stderr starts with `kiln-devops: `,
after `::error::` where it is a GitHub annotation. Where it runs another tool (a
smoke import, tests, a scan, `gh`, `git`), a failure of that tool passes its
exit status through.

`validate → sonar → release`, with the release job a matrix over the workspace
members for `python-lib`.

Every archetype's stages run in this order, each a stack-specific `task` or not
applicable: `validate`, `test`, `integration`, `smoke`, `suites`, `sonar`,
`release`, `verify-release`, `docs`, then `ci-ok`, with `plan` selecting the
units before `test`. Docs, release and the post-release install are stages of
`ci.yml`, never a separate workflow.

`kiln-devops` imports the standard library and `packaging`, no framework and
nothing else from `rn_forge`, and no other kiln code imports it.

A `python-lib` workspace gets change-scoped tests and an ordered release,
planned by `kiln-devops` ([ADR-0017](../adr/ADR-0017.md)) through the public
`ci:*` task namespace, outside the root vocabulary
([ADR-0014](../adr/ADR-0014.md)):

- `ci` namespace: `ci:plan`, `ci:adapters`, `ci:test -- <package>`,
  `ci:integration`, `ci:smoke`, `ci:suites`, `ci:release:build`,
  `ci:release:publish` and `ci:verify-release`.
- `python-lib` jobs, in order: `validate`, `dependency-review`, `plan`, `test`,
  `integration`, `smoke`, `suites`, `sonar`, `release`, `verify-release`,
  `ci-ok`.

[CI](../architecture/ci.md#python-lib-event-by-event) walks through each event.

A `node-lib` repository's `ci.yml` runs `test-local` on a GitHub runner unless
the repository variable `USE_NX_CLOUD` is `true` (or a dispatch checks
`use-nx-cloud`), which selects `test-cloud` on Nx Cloud agents instead.

A `node-lib` repository's `validate` job runs `task ci:validate`, the checks
that do not run Nx and the repository's own `[tasks.extra_refs]`, because
`test-cloud` or `test-local` runs lint, test and build on the affected projects.
`task validate` is unchanged locally.

A `node-lib` repository releases from `ci.yml` (`[ci] release = "nx-dispatch"`,
its default), as the `release` and `verify-release` jobs. The version is bumped
in a pull request (`task version -- <patch|minor|major|x.y.z>`); on a push to
the default branch, after `checks-ok`, `release` tags `v<version>`, creates the
GitHub Release and publishes it last. `nx-dispatch` does not publish to npm;
`release = "npm"` also publishes to npm by trusted publishing. The tag is pushed
with a GitHub App token; CI never commits. It may call `nx start-ci-run` and
`nx fix-ci` directly, the only `ci-entrypoint` exemption
([ADR-0015](../adr/ADR-0015.md)).

The `node-lib` release group is `release_group`: `fixed` (the default) releases
every publishable project under one `v<version>` tag; `independent` releases
each as `<project>-v<version>`.

The rules:

- `ci-pins` reads every workflow and action file under `.github/workflows/` and
  `.github/actions/` that kiln does not manage, `ci-entrypoint` every
  workflow, and `ci-hooks` every declared hook and job; all three run in
  `task lint`.
- Workflow linting, dependency updates, a dependency audit and release
  provenance are standard; the secret scan and the licence check are on by
  default. No switch removes `validate` or `ci-ok`.
- Repeated setup lives in the committed composite action
  `.github/actions/setup`, not in a copy per job.
- Every `uses:` is SHA-pinned with the version in a trailing comment; every job
  declares least-privilege `permissions:`; the workflow declares
  `concurrency:` per ref. Dependabot watches the repository's hook actions,
  `github-actions` at `/` with the actions kiln pins ignored, `uv`, and `npm`
  on a repository with a Node workspace; generated files are pinned by kiln.
- Action SHAs in generated files are kiln's. They move when `core/pins.toml`
  changes and a repository moves `[kiln] ref` and runs `kiln apply`; an edit
  in place is drift, so `kiln doctor` fails, `kiln apply` refuses and
  answering `y` when `kiln apply` asks on a terminal (or `--force-all`, or
  `--force <path>` in a script) restores kiln's SHA, keeping a backup under
  `.rn-forge/kiln/backups`. Dependabot's `uv` and `npm` pull requests edit
  `pyproject.toml`, `package.json` and `pnpm-lock.yaml`, which are not
  managed, so they are not drift.
- Every `actions/checkout` sets `persist-credentials: false`, except a job that
  pushes with the checkout token (`python-lib`'s `docs`, which runs
  `mike deploy --push`). The workflows pass `zizmor --offline` and
  `actionlint` in `task lint`.
- Every archetype's CI has a `dependency-review` job after `validate`: it runs
  on pull requests only, with `contents: read`, and `ci-ok` needs it, so a
  skipped run on a push is a pass. `task lint` also audits the locked
  dependencies with `pip-audit` (`lint:audit`); a vulnerability that cannot be
  fixed is accepted in `[ci.checks] pip-audit` (`ignore` entries with `id` and
  `reason`).
- The `release` job attests what it ships before it publishes: build provenance
  (`actions/attest`) over each distribution and its CycloneDX SBOM, which
  `task build` writes beside them as `*.cdx.json` and lists runtime
  dependencies only. `id-token: write` and `attestations: write` are on that
  job alone (and `python-lib` splits `ci:release` into `ci:release:build` and
  `ci:release:publish` with the attestation between them). The release carries
  the wheels, the sdists and the `*.cdx.json`, and nothing else.
- `UV_LOCKED: "1"` at workflow level: CI resolves the committed lockfile and
  never rewrites it.
- The Sonar job is skipped for fork pull requests, whose workflows cannot see
  `SONAR_TOKEN`. Validation stays required. It is also skipped when a job it
  waits on failed or was cancelled, a timeout included, because that job's
  coverage is missing.
- `sonar.qualitygate.wait=true`, and `release` depends on `sonar`. Submitting an
  analysis is not passing a gate.
- Release runs only on the default branch, never on a pull request, and only for
  units whose every check passed. A dispatched release on the default branch,
  gated on a green CI run ([ADR-0015](../adr/ADR-0015.md)), satisfies this.
- `[ci] release = "pypi"` (`python-lib` only) does everything `tag-exists` does
  and uploads each package to pypi.org by trusted publishing
  (`uv publish --trusted-publishing always`, with each wheel's and sdist's PEP
  740 `*.publish.attestation`, which `ci:release:sign` writes) first, unless
  pypi.org already has the version, so a published GitHub release implies the
  version is on PyPI. The package's `CHANGELOG.md` section is the release
  notes, and a per-package release is never "Latest". A `workflow_dispatch`
  with `testpypi` set runs the release job in the `testpypi` environment
  instead: it uploads every package to test.pypi.org unless that has the
  version, and creates no tags and no GitHub releases. `verify-release` then
  installs `name==version` from PyPI, retrying up to ten times. Once per
  repository, the owner creates the GitHub environments `pypi` (deployment
  branch `main`) and `testpypi`, and adds a trusted publisher per package on
  pypi.org and test.pypi.org, naming workflow `ci.yml` and the environment
  (not `_release.yml`; PyPI rejects an upload from a called workflow); kiln
  does not automate either.
- Release is idempotent: the **release**, not the tag, is the record of what
  shipped, and the tag is created by the publish step itself. A failed publish
  is therefore resumable; a tag-first design made it permanent.

### A long-lived working branch

A rendered `ci.yml` runs on pushes and pull requests to `main` only. A working
branch that lives longer than one change is checked by a **draft pull request**
from it into `main`:

- it is opened when the branch is, and stays a draft until the branch's work is
  ready to land;
- CI and Sonar then run on every push to the branch, and no extra run is added;
- `KILN_DOCTOR_FULL` follows `[ci] doctor_full`: under `default-branch` a pull
  request run does not set it, because it is not a push to the default branch;
- Dependabot still targets `main`, so the branch's lock is updated by hand;
- the pull request is closed when the branch's work reaches `main`.

### The releasing runbook

- kiln owns `docs/runbooks/releasing.md` whole. It renders the page for the
  archetype and the `[ci]` release settings, regenerates it, and `task lint`
  fails on an edit in place. It renders only where kiln generates a release.
- The page says what the generated pipeline does. It is written once, in kiln,
  and changes in the same commit as the pipeline: `_release.yml`,
  `_verify-release.yml`, the `version` verb, or the evidence page, which is a
  listed step when `release-evidence` is on.
- A repository's own release steps, those that depend on its registry,
  dependencies or history, go in `docs/runbooks/releasing-repo.md`. kiln seeds
  it once, never rewrites it, and the managed page links to it.
- A wrong or missing generic step is fixed in kiln, or goes in
  `releasing-repo.md` when it is the repository's own.

## 9. Configuration

`.rn-forge/kiln/config.toml` is the one committed input
([ADR-0004](../adr/ADR-0004.md)). It is a pydantic strict model; every failure
is reported with its dotted path, never just the first. kiln owns its namespace
under `.rn-forge/kiln/`; sibling directories under `.rn-forge/` belong to other
tools and are ignored by kiln.

```toml
schema_version = 1

[repository]
name = "my-tool"
owner = "my-org"            # the GitHub owner; required, no default
archetype = "python-tool"  # python-app | python-tool | python-lib
                           # python-web-api | python-web-app
                           # node-lib | docs-site
                           # node-web-app   (deferred)
description = "What this repository is."
                           # optional; mkdocs.yml's site_description

[kiln]
ref = "0123456789abcdef0123456789abcdef01234567"  # the commit of kiln this repository runs
track = "v0.1.0"           # the release tag or branch it was taken from

[docs]
site_dir = ".docs-site"
port = 8080                # the port `task docs:serve` listens on, on 127.0.0.1
work = true                # false turns the work-item model off (section 2)

[ci]
sonar = true               # docs-site takes only false, and `kiln new` writes it
sonar_exclusions = []      # paths added to the archetype's own sonar.exclusions
sonar_coverage_exclusions = []
                           # paths Sonar counts but does not expect to have coverage
release = "tag-exists"     # tag-exists | pypi | nx-dispatch | npm | none
                           # npm: node-lib only; nx-dispatch plus an npm upload
                           # pypi: python-lib only; tag-exists plus a PyPI upload (section 8)
                           # nx-dispatch: node-lib only, and its default; tag-exists and pypi
                           # are refused there. Unset, the archetype's default applies.
                           # none: no release (node-lib renders no release or verify-release job);
                           # docs-site takes only none, and its default is none

# [[ci.checks.pip-audit.ignore]]   # optional: a vulnerability the audit accepts; a table
# id = "PYSEC-0000-0000"           # only, never a boolean; id and reason are both
# reason = "not reachable: we never parse untrusted input with it"   # required, ids unique

[ci.hooks]
setup = ["./.github/actions/setup-node"]
                           # optional: local composite actions the setup action runs as its
                           # last steps; ./.github/actions/<name>, not setup, no repeats

[[ci.jobs]]
name = "golden-render"
uses = "./.github/workflows/golden-render.yml"
events = ["pull_request"]
contents = "read"          # read | write; the job's contents permission, read by default
                           # optional: a reusable-workflow call after validate; uses is
                           # ./.github/workflows/<file>.yml, not ci.yml; name is kebab-case
                           # and not a generated job's; events defaults to all three;
                           # contents = "write" for a job that creates releases

[tasks]
includes = [{ namespace = "self", taskfile = "tasks/self.yml" }]

[tasks.extra_refs]
lint = ["self:check:dist"]

[tasks.command_overrides]
"python:test" = "uv run pytest -q -p no:randomly"

[archetype]                      # the keys below, by archetype
# python-lib:
# packages = ["packages/rn-forge-commons", "packages/rn-forge-django"]
# import_contracts = "own"       # optional: "kiln" (default) renders the contracts; "own" leaves them to the repo
# modules = { "packages/rn-forge-commons" = "rn_forge.commons" }  # optional: dotted import module; default is the path name with `-` as `_`

# python-app, python-tool:
# packages = []                  # internal-only; never published; the root package depends on each
# raw_imports = []               # optional: file globs allowed to import a module pykit replaces (TID251)
# module = "rn_forge.agentkit"   # optional: dotted import module; default is the repository name with '-' as '_'
#
# python-web-api:
# packages = []                  # internal-only; never published; the API depends on each
# backend = "fastapi"            # fastapi (shipped) | django (untested)
# api_dir = "apps/api"
# api_port = 8000                # the API dev server's port
#
# python-web-app:
# packages = []                  # internal-only; never published; the API depends on each
# backend = "fastapi"            # fastapi (shipped) | django (untested)
# frontend = "angular"           # angular (shipped) | react | svelte (untested)
# api_dir = "apps/api"
# web_dir = "apps/web"
# api_port = 8000                # the API dev server's port
# web_port = 4200                # the frontend dev server's port; differs from api_port

[cli]                            # shared CLI design; read by rn-forge-cli, not by kiln
name = "my-tool"
help = "What this tool does."
distribution = "my-tool"
# extend = "my_tool.cli:root"          # options on the root command; also on a [[cli.commands]] entry

[lifecycle]                      # python-tool only; read by rn-forge-tooling, not by kiln
product = "my_tool.product:PRODUCT"
# extend = "my_tool.cli:self_group"    # options on `self`, run before any verb

# [lifecycle.commands.install]
# extend = "my_tool.lifecycle:install" # options added to `self install`
# [lifecycle.commands.repair]
# target = "my_tool.lifecycle:repair"  # adds `self repair`
```

kiln copies `[cli]` and `[lifecycle]` into the package's `cli.toml` as written,
`extend` and `[lifecycle.commands.<name>]` included, and does not validate them:
`rn-forge-cli` and `rn-forge-tooling` refuse a bad entry, naming the key.

`--backend` and `--frontend` map to the matching keys under `[archetype]`,
validated by the archetype's own model. They select an implementation library,
never a topology ([ADR-0005](../adr/ADR-0005.md)): a pnpm-managed Nx workspace —
Nx's own documented shape — is what the `-app` archetypes mean, and the presence
of a separate frontend package is what separates `python-web-app` from
`python-web-api`. A flag value without a golden repo, or an archetype or flag
value with no adopter, is `untested`: `kiln new` refuses it without
`--allow-untested`.

The archetype selects the toolchain and which components exist. Reject a backend
or frontend selector when that archetype has no corresponding component, and
reject implementations outside its supported values. `frontend = "none"` cannot
turn a web app into an API-only repo. There is no `framework` alias,
`web_runner`, `stack`, or separate `runtime` selector. Additional ecosystems
such as Java require new archetypes; none is planned.

### The command set

The root commands are `new`, `apply`, `upgrade`, `configure`, `diff`, `doctor`,
`generate docs`, `generate package` and `prompt`. The installed tool is managed
under `self`: `install`, `upgrade`, `uninstall`, `cleanup`, `status` and
`doctor`. The root `--version` flag shows the version. `apply` rewrites
`config.toml` as kiln renders it, the comments and defaults, and changes no key
set by hand. `diff` takes the files to show; `diff --old <path>` compares with
another checkout and takes none. `upgrade --pin-only` moves only the pin, and
`upgrade` runs the target's `repo-upgrade`, a hidden command whose name and
options stay stable. Every answer a command asks for has a flag or a
`config.toml` key, and without a terminal a missing value fails naming its flag.

### A sparse configuration

`config.toml` holds the repository's choices as active keys. Every other key is
written commented out, with its description and kiln's current default, and
follows the running kiln: a kiln upgrade that changes a default reaches it with
no config change. `kiln new` makes active only the values that differ from the
defaults; a key set by hand stays active even when it equals the default. A key
whose default is resolved from other keys, such as `ci.release`, is written
commented with the value it resolves to.

`kiln new --config <path>` reads a local `config.toml` as the repository's
starting choices, under the flags, and does not record it. **Lists replace**: a
flag that sets a list owns the whole list.

| Command | Reads | Writes |
| -- | -- | -- |
| `kiln apply` | only the committed `config.toml` | `config.toml` as kiln renders it: the comments and commented defaults |
| `kiln doctor`, `kiln diff` | only the committed `config.toml` | — |
| `kiln upgrade [REF]` (`task kiln:upgrade`) | the committed `config.toml`, with the target kiln's schema and defaults | `config.toml` re-rendered with the same keys active, at the target's `schema_version`; then applies, formats and validates; a failure restores the previous pin, files and locks |

`kiln configure [PREFIX]` asks for each key on a terminal, previews the change
and applies it; it writes nothing a hand edit and `kiln apply` could not.

Every load validates against the running kiln's schema; a config written by a
newer kiln is refused with the version it needs.

## 10. kiln's architecture baseline

kiln renders its architecture records under `docs/adr/kiln/`, as decided in
[ADR-0010](../adr/ADR-0010.md); the conditions below say which apply where.
Record IDs are global and are never renumbered or reused. A repository departs
from a record through an ADR of its own naming it. ARCH-0001 and ARCH-0002 apply
to `python-app`, `python-tool` and the API member of the web archetypes,
ARCH-0003 applies to `python-lib`, ARCH-0004 applies to the FastAPI cells
(`python-web-api` and `python-web-app` with `backend = "fastapi"`), ARCH-0005
applies to `python-web-app` with `backend = "fastapi"`, ARCH-0006 applies to
every non-workspace repository with a `[cli]` table, and `node-lib` has none.
The `dependencies-point-inward` contract in `.importlinter` renders for every
repository with one root package: not for a workspace, `node-lib` or
`docs-site`.
