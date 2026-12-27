# The generator

How `kiln` is put together: its modules, its configuration, the archetypes, what
it owns, its commands, the architecture baseline and cutovers. The decisions are
[ADR-0001](../adr/ADR-0001.md), [ADR-0003](../adr/ADR-0003.md),
[ADR-0004](../adr/ADR-0004.md), [ADR-0005](../adr/ADR-0005.md),
[ADR-0010](../adr/ADR-0010.md), [ADR-0019](../adr/ADR-0019.md),
[ADR-0022](../adr/ADR-0022.md) and [ADR-0025](../adr/ADR-0025.md); the rules are
in [the standard](../reference/standard-repo.md).

## Modules

The modules are `core`, `python`, `node`, `docs`, `tasks`, `cicd` and
`instructions`, registered in `composition/registry.py`. A module declares its
`kiln new` options, renders its `artifacts()` and names the root dependency
groups it needs. Its configuration schema is a section of `config.toml`, and its
render-free checks live in its `checks/` package, listed in
`rn_forge/kiln/checks.py`. Composition belongs to kiln: an archetype's manifest
names the modules it enables and their order. Two modules may not claim the same
option.

A module is a template set plus its checks, which keeps kiln from becoming a
catch-all. Import contracts in `.importlinter` keep a concern module off its
siblings, keep the composer above the modules, and keep the checks free of
rendering. The CI planner is not a module; see [CI](ci.md#the-planner).

The layers, top down, are the commands; the composer (`composition/`), the check
list and the migrations; the concern modules; `config.py`; and the archetype
manifests and shared helpers. `config.py` sits below the modules because they
all read it, and its imports of their schemas are the only ones that point up
([ADR-0030](../adr/ADR-0030.md)). A module's `__init__.py` loads its renderers
only when asked, so the checks run without them.

## Configuration

`.rn-forge/kiln/config.toml` is the one committed input. It holds the
repository's choices as active keys; every other key is written commented out
and follows the pinned kiln's default. `apply`, `diff` and `doctor` read only
this file, so the same checkout and pin render the same bytes anywhere.

`kiln new` builds the file from defaults, flags and an optional `--config`
starting file, which it does not record.

The schema is one static model. The `[archetype]` table is the exception in
shape only: the archetype's manifest names the model that validates it, built
from parts that the python and node modules own. `kiln upgrade` rewrites
`config.toml` with the same keys active at the target's `schema_version`. A
config written by a newer kiln is refused. The schema and the commands are in
[the standard, section 9](../reference/standard-repo.md#9-configuration).

## Archetypes and flags

An archetype is a manifest, `archetypes/<name>/archetype.toml`: its modules,
layout, release modes, forbidden tools, required gate tasks, dependency sets and
untested values. A flag picks an implementation within the shape, such as
`--backend`. `kiln new` refuses an untested value without `--allow-untested`.
[The catalogue](../reference/standard-repo.md#archetype-catalogue) lists the
archetypes.

Code reads what a manifest declares, such as its layout or whether it has a
frontend, and does not compare archetype names. Each selector has one table with
a row per value, saying what that value renders.

`kiln new` runs the upstream scaffolders, uv and then Nx, once, into a staging
directory. What they write belongs to the repository, apart from the files and
blocks kiln renders over it ([ADR-0003](../adr/ADR-0003.md)).

`docs-site` is the shape with no code. It enables `core`, `docs`, `tasks`,
`cicd` and `instructions`; `kiln new` writes a root `pyproject.toml` with no
package, carrying only the tooling. Its release mode is `none` and Sonar is
fixed off. It renders no architecture record, and fewer
[root verbs](../reference/standard-repo.md#1-one-entrypoint).

## Ownership

Every path has one kind, listed in
[the standard, section 2](../reference/standard-repo.md#2-one-owner-per-file-or-per-block).
An apply renders and classifies every artifact before writing, stages the
changes, backs up what it replaces and writes `state.json` last. A footprint of
every path to be written, migrations included, puts the files back on failure
and leaves every other file alone ([ADR-0029](../adr/ADR-0029.md)).

A derived region is computed from the repository's own inputs: its docs tree,
`docs/_areas.yml`, spec and release pages and configured packages. kiln keeps no
hash for it; it regenerates it and compares. So adding a page never makes kiln's
baseline stale. It does the same for the one derived region inside a managed
file, the `mkdocs.yml` navigation, by hashing the file with that region emptied.
A check may read any input it needs, which gives kiln no ownership of that
input.

## The command set

The root commands work on the repository: `new`, `apply`, `upgrade`,
`configure`, `diff`, `doctor`, `generate` (`docs` and `package`) and `prompt`.
`self` holds the installed tool's lifecycle. `upgrade` runs the kiln at the
target ref, so the only place two kiln versions meet is one hidden command. The
rendered `task` verbs call these commands, so a repository's own vocabulary
stays stable when a command is renamed. The exact rules are in
[the standard](../reference/standard-repo.md#the-command-set).

`apply` and `upgrade` share one reconcile step: run the migrations, plan,
approve, write and check, restoring what was written if any part fails. kiln is
pinned by commit and runs outside the repository's lock, so kiln's dependencies
and the repository's never have to agree.

## The architecture baseline

The `docs` module renders the records that apply to a configuration into
`docs/adr/kiln/`, with an index and a kiln block in `docs/adr/index.md`. The
catalogue in `modules/core/architecture.py` gives each record its condition on
layout, backend, frontend and CLI table, so a repository gets the union of what
applies. A record an import contract can enforce is enforced in kiln's block of
`.importlinter`: the layers contract for dependencies pointing inward, the edge
contract for the web framework and the independence contract for command
modules. The rest is left to review and to the type checker. Every layer is
optional, because a tier exists only once code needs it. The edge contract
covers the modules below `domain` and `services`, not an import in either
package's own `__init__.py`: naming the package would fail every repository that
has not created it, and a render reads only the configuration.

`kiln new` and `kiln generate package` may also write starter source: working
plumbing that uses the declared rn-forge libraries. `apply` never writes it
again.

## Cutovers

A repository with an earlier lineage moves onto kiln by overlaying a reference
built with `kiln new`; [the runbook](../runbooks/cutover.md) has the steps.
`kiln diff --old <path>` lists how the old checkout differs, so each difference
the repository keeps is decided in its own story. One that belongs inside a
managed file goes back to kiln as config or code. kiln only classes the files.
How an old layout maps onto the new one differs for every repository, so kiln
takes on a porting step only when two ports repeat it.

## How renders are proven

The templates are the authored source, so kiln proves their output at three
depths. Each catches what the one before it cannot.

- **Snapshots.** For each archetype and flag cell, the files kiln's own code
  renders are committed under `tests/fixtures/snapshots/`. The render runs in
  process, with no subprocess and no network, so `task test` can compare it on
  every run.
- **The render matrix.** `kiln new` runs for real in each cell, scaffolders
  included, into the gitignored `.goldens/`. Each cell then runs its own gate,
  which proves that what kiln renders works together. On every pull request
  that changes more than documentation, CI renders every cell and validates
  the `python-lib`, `python-web-app`, `node-lib` and `docs-site` ones.
- **Parity.** Cells that share a toolchain are compared with each other, so an
  archetype cannot drift from its siblings unnoticed.

A snapshot diff is what a template change is reviewed as.
[The standard](../reference/standard-repo.md#the-render-matrix) holds the render
and snapshot commands.

The tests assert behaviour, not the text a snapshot already shows. They take
names from kiln's constants, and they do not depend on the machine or, unless
marked, the network.
