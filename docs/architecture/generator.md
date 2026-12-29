# The generator

kiln has to turn a few choices made by a repository into many files, and keep
those files right as kiln and the repository both change. The difficulty is that
the repository is also edited by people. kiln must know which bytes are its own,
and must never lose what somebody else wrote.

It does this in one direction. A repository states its choices in one committed
file, `.rn-forge/kiln/config.toml`. Its *archetype*, the kind of repository it
is, names the *modules* that take part, and each module renders the files it is
responsible for. kiln then compares the result with what it wrote last time,
recorded in `.rn-forge/kiln/state.json`, and with what is on disk. Only then
does it write.

```mermaid
flowchart TD
    config["config.toml<br/>the repository's choices"] --> archetype["The archetype<br/>names the modules and their order"]
    archetype --> modules["Each module renders<br/>its files and blocks in memory"]
    modules --> plan["kiln compares each one with<br/>the record and the file on disk"]
    state["state.json<br/>what kiln last wrote"] --> plan
    plan --> gate{"Does a change still<br/>need approval?"}
    gate -->|yes, without a terminal| stop["kiln writes nothing"]
    gate -->|yes, on a terminal| ask["kiln asks, and leaves<br/>alone what you decline"]
    gate -->|no| write["kiln backs up and writes the files,<br/>then writes state.json last"]
    ask --> write
    write --> check["kiln checks the files it owns"]
    check -->|a check fails| restore["kiln puts the files back"]
```

The rest of this page follows that path: the modules, the configuration, the
archetypes, what kiln owns, the commands, the architecture records it adds,
moving an existing repository onto it, and how kiln proves its output. The exact
rules are in [the standard](../reference/standard-repo.md). Unfamiliar words are
in [kiln's words](../guides/terms.md).

## Modules

A module is one concern of a repository, with the files it writes and the checks
it runs. They are `core`, `python`, `node`, `docs`, `tasks`, `cicd` and
`instructions`, registered in `composition/registry.py`. They ship together in
one distribution that a repository pins ([ADR-0001](../adr/ADR-0001.md)), so
kiln's configuration, templates and checks are always of the same version.

A module declares its `kiln new` options, renders its `artifacts()` (the files
and blocks it owns or starts) and names the development tools it needs, which
kiln lists in the dependency groups of the root `pyproject.toml`. Its
configuration schema is a section of `config.toml`. Its checks that read your
files without rendering any template live in its `checks/` package and are
listed in `rn_forge/kiln/checks.py`.

kiln owns how modules are combined: an archetype's manifest names the modules it
enables and their order, and two modules may not claim the same option. A module
may own its options, its artifacts and the checks over them, and nothing else.
That limit keeps kiln from growing into a home for anything a repository might
need. Import contracts in `.importlinter`, rules about which package may import
which, keep a concern module off its siblings, keep the *composer* (the code
that puts the modules together) above the modules, and keep the checks from
loading the template engine. The CI planner is not a module
([CI](ci.md#the-planner)).

The layers, top down, are:

1. the commands
1. the composer (`composition/`), the check list and the migrations (one-off
   steps that bring an older repository up to date)
1. the concern modules
1. `config.py`
1. the archetype manifests and shared helpers

`config.py` sits below the modules because they all read it, and its imports of
their schemas are the only ones that point up ([ADR-0030](../adr/ADR-0030.md)).
A kiln module's `__init__.py` loads its renderers only when asked, so the checks
run without them.

## Configuration

`.rn-forge/kiln/config.toml` is the one committed input. It holds the
repository's choices as active keys. Every other key is written commented out
and follows the default of the *pinned* kiln, the version the repository names.
`apply`, `diff` and `doctor` read configuration from this file alone, so the
same checkout and pin render the same bytes on any machine
([ADR-0004](../adr/ADR-0004.md)). A setting on one developer's machine can never
make their output differ from CI's.

`kiln new` builds the file from defaults, flags and an optional `--config`
starting file, which it does not record.

The schema is one static model. The `[archetype]` table is the exception in
shape only: the archetype's manifest names the model that validates it, built
from parts that the python and node modules own. `kiln upgrade` rewrites
`config.toml` for the newer kiln: the same keys stay active, and
`schema_version`, the version of the file's format, becomes that kiln's. kiln
refuses a config written by a newer kiln. The schema and the commands are in
[the standard, section 9](../reference/standard-repo.md#9-configuration).

## Archetypes and flags

Repositories of different kinds need different layouts and tools. An archetype
is a manifest, `archetypes/<name>/archetype.toml`, that fixes that shape: its
modules, layout, release modes, forbidden tools, the tasks `task validate` must
run, dependency sets and untested values. A flag, such as `--backend`, picks an
implementation within the shape ([ADR-0005](../adr/ADR-0005.md)). `kiln new`
refuses an untested value, from a flag or the `--config` file, without
`--allow-untested`. It always refuses a frontend it cannot create.
[The catalogue](../reference/standard-repo.md#archetype-catalogue) lists the
archetypes.

Code reads what a manifest declares, such as its layout or whether it has a
frontend, and does not compare archetype names. Each choice, such as the
backend, has one table with a row per value, saying what that value renders.

`kiln new` runs the upstream scaffolders, uv and then Nx, once, into a temporary
folder. What they write belongs to the repository, apart from the files and
blocks kiln renders over it ([ADR-0003](../adr/ADR-0003.md)).

`docs-site` is the shape with no code ([ADR-0025](../adr/ADR-0025.md)). It
enables `core`, `docs`, `tasks`, `cicd` and `instructions`. `kiln new` writes a
root `pyproject.toml` with no package, carrying only the tooling. Its release
mode is `none` and Sonar is fixed off. It renders no architecture record, and
fewer [root verbs](../reference/standard-repo.md#1-one-entrypoint).

## Ownership

Two writers of the same bytes cannot tell an intended change from a mistake, so
kiln owns a file or a fenced block completely or not at all
([ADR-0003](../adr/ADR-0003.md)). Every path has one kind, listed in
[the standard, section 2](../reference/standard-repo.md#2-one-owner-per-file-or-per-block).

Ownership is about writing. A check may read any file it needs, such as your
`pyproject.toml`, without that file becoming kiln's.

An apply renders and classifies every artifact before it writes. A change that
could lose work, such as an edit to a managed file, needs your approval. Without
a terminal, one unapproved change stops the whole apply. There you approve one
change with `task kiln:apply -- --force <path>`, or every change with
`-- --force-all`. On a terminal kiln asks about each, and leaves alone the ones
you decline. kiln then stages the changes, backs up what it replaces and writes
`state.json` last. It first records a *footprint*, every path it is about to
write, migrations included. On a failure it puts those files back and leaves
every other file alone ([ADR-0029](../adr/ADR-0029.md)).

A *derived region* is a fenced part of a file that kiln computes from the
repository's own inputs: its docs tree, `docs/_areas.yml`, spec and release
pages and configured packages. kiln keeps no hash for it. It regenerates the
region and compares, so adding a page never makes kiln's record stale.

`mkdocs.yml` is a managed file with one derived region in it, the navigation.
kiln does keep a hash for this file, but computes it with the navigation
emptied. So a new page changes only the region, and an edit anywhere else in the
file is drift.

## The command set

The root commands work on the repository: `new`, `apply`, `upgrade`,
`configure`, `diff`, `doctor`, `generate` (`docs` and `package`) and `prompt`.
`self` holds the installed tool's own lifecycle
([ADR-0022](../adr/ADR-0022.md)). The rendered `task` verbs call these commands,
so the words you type in a repository stay the same when a command is renamed.
The exact rules are in
[the standard](../reference/standard-repo.md#the-command-set).

`upgrade` runs the kiln at the target ref, so the only place two kiln versions
meet is one hidden command. `apply` and `upgrade` share the same steps: run the
migrations, plan, approve, write and check, restoring what was written if any
part fails. kiln is pinned by commit and runs outside the repository's lock, so
kiln's dependencies and the repository's never have to agree.

## The architecture baseline

A new repository also starts with a stated design for its product code
([ADR-0010](../adr/ADR-0010.md)). The `docs` module renders the records that
apply to a configuration into `docs/adr/kiln/`, with an index and a kiln block
in `docs/adr/index.md`. The catalogue in `modules/core/architecture.py` gives
each record its condition on layout, backend, frontend and CLI table, so a
repository gets the union of what applies.

Some records can be enforced by an import contract, and those are enforced in
kiln's block of `.importlinter`:

- The *layers contract* makes dependencies point inward.
- The *edge contract* stops the code that holds your business rules, in the
  `domain` and `services` subpackages, from importing the web framework
  (`fastapi` and `starlette`).
- The *independence contract* stops one command's Python file from importing
  another's.

The rest is left to review and to the type checker.

Every layer is optional, because a repository creates one only once its code
needs it. For the same reason the edge contract names what is inside `domain`
and `services`, not the two packages themselves. Naming a package would fail
every repository that has not created it, and kiln cannot look first, because a
render reads only the configuration. The cost is that an import in either
package's own `__init__.py` is not caught.

`kiln new` may also write starter source: working plumbing that uses the
declared rn-forge libraries. `apply` never writes it again.

## Cutovers

A repository with a history of its own moves onto kiln by a *cutover*: laying a
reference built with `kiln new` over it and reviewing the difference
([ADR-0019](../adr/ADR-0019.md)). [The runbook](../runbooks/cutover.md) has the
steps. `kiln diff --old <path>` lists how the old checkout differs, so each
difference the repository keeps is decided in its own story. One that belongs
inside a managed file goes back to kiln as config or code.

kiln only lists the files and labels each one. It does not carry anything
across. How an old layout maps onto the new one differs for every repository, so
kiln takes on a porting step only when two ports repeat it.

## How renders are proven

The templates are what people write, so kiln has to prove what comes out of
them. It does so at three depths, and each catches what the one before it
cannot.

- **Snapshots.** For each cell, one archetype with one set of flags, the files
  kiln's own code renders are committed under `tests/fixtures/snapshots/`. The
  render runs in process, with no subprocess and no network, so `task test`
  can compare it on every run.
- **The render matrix.** `kiln new` runs for real in each cell, scaffolders
  included, into the gitignored `.goldens/`. Each cell then runs its own
  checks, which proves that what kiln renders works together. On every pull
  request that changes more than documentation, CI renders every cell and
  validates the `python-lib`, `python-web-app`, `node-lib` and `docs-site`
  ones.
- **Parity.** Cells that share a toolchain are compared with each other, so an
  archetype cannot come to differ from its siblings unnoticed.

A template change is reviewed as a snapshot diff.
[The standard](../reference/standard-repo.md#the-render-matrix) holds the render
and snapshot commands.

The tests assert behaviour, not the text a snapshot already shows. They take
names from kiln's constants, and they do not depend on the machine or, unless
marked, the network.
