# kiln's words

kiln uses some ordinary words in its own way. Each is explained here in a line
or two, with a link to the page that says more. If you write docs, use these
names and no others, because a second name makes a reader look for a second
thing.

- **Archetype** — the kind of repository kiln makes, such as `python-lib` or
  `docs-site`. It decides which parts of kiln apply and how the repository is
  laid out. See
  [archetypes and flags](../architecture/generator.md#archetypes-and-flags).
- **Baseline** — kiln's record of what it last wrote, in
  `.rn-forge/kiln/state.json`, which checks compare your files against. The
  *architecture baseline* is something else: kiln's set of design records for
  product code. See
  [the state baseline](../reference/standard-repo.md#7-the-state-baseline) and
  [the architecture baseline](../architecture/generator.md#the-architecture-baseline).
- **Block** — a fenced part of a file that is otherwise yours. kiln writes the
  lines between the markers and you keep the rest. See
  [one owner per file](../reference/standard-repo.md#2-one-owner-per-file-or-per-block).
- **Cell** — one archetype with one set of options, which kiln renders to prove
  that the combination works. The repository `kiln new` makes for a cell is
  its *golden*. See
  [how renders are proven](../architecture/generator.md#how-renders-are-proven).
- **Cutover** — moving a repository with its own history onto kiln, by laying a
  freshly generated repository over it. See
  [cutovers](../runbooks/cutover.md).
- **Derived region** — a fenced part of a file that kiln builds from your own
  content, such as the navigation in `mkdocs.yml`. A region that is out of
  date is not drift: a check reports it, and `task docs:generate` rebuilds it.
  See [ownership](../architecture/generator.md#ownership).
- **Drift** — a change made to a file or block that kiln owns, so that it no
  longer matches what kiln wrote. kiln reports it and does not overwrite it
  unless you approve. See
  [recovering from drift](../runbooks/recovering-from-drift.md).
- **Gate** — a set of checks that must pass before work moves on, usually
  `task validate`. See [the gate, in full](development.md#the-gate-in-full).
- **Golden** — a whole working repository that `kiln new` really generated for
  one cell, and that then runs its own checks. It is never committed, unlike a
  snapshot. See
  [the render matrix](../reference/standard-repo.md#the-render-matrix).
- **Managed** — a file that kiln owns and writes in full. You change it by
  editing `.rn-forge/kiln/config.toml` and applying again, not by editing it.
  See
  [one owner per file](../reference/standard-repo.md#2-one-owner-per-file-or-per-block).
- **Member** — one package in a workspace, a repository of several packages. A
  repository with one package counts as a workspace of one member. See
  [Python archetypes](../architecture/ci.md#python-archetypes).
- **Module** — one concern inside kiln, such as `docs` or `cicd`, with the files
  it writes and the checks it runs. An archetype chooses which ones it uses.
  See [modules](../architecture/generator.md#modules).
- **Pin** — the exact version of kiln a repository uses, recorded as
  `[kiln] ref` in its configuration. Moving the pin is how you upgrade. See
  [the pinned kiln](../architecture/ci.md#the-pinned-kiln).
- **Planner** — the program, run as `kiln-devops`, that decides in CI which
  packages to test and release. See
  [the planner](../architecture/ci.md#the-planner).
- **Root verb** — a `task` command with the same name in every repository, such
  as `task lint`. What it runs depends on the archetype. See
  [one entrypoint](../reference/standard-repo.md#1-one-entrypoint).
- **Scaffolded** — a file that `kiln new` wrote once when it created the
  repository, or `kiln generate package` when it added a package. It is yours
  from then on, and kiln never writes it again. See
  [one owner per file](../reference/standard-repo.md#2-one-owner-per-file-or-per-block).
- **Seeded** — a file that kiln writes once if it is missing, then leaves to
  you. `task kiln:apply` creates it again if you delete it, unlike a
  scaffolded file. See
  [one owner per file](../reference/standard-repo.md#2-one-owner-per-file-or-per-block).
- **Snapshot** — the committed text of only the files kiln's own templates
  render for one cell, which every test run compares. Unlike a golden, it is
  not a working repository. A template change is reviewed as the difference in
  snapshots. See
  [how renders are proven](../architecture/generator.md#how-renders-are-proven).
