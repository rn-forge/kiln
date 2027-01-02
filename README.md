# kiln

Setting up a repository means writing the same task runner, CI workflows,
linters and docs site again, and then watching each copy change in its own way.
kiln does that setup for you. It generates a new repository to one standard, and
later checks that the files it owns still match. You pick an *archetype*, the
kind of repository you want, such as `python-tool` or `docs-site`, and write
your own code in it.

kiln writes and keeps up to date:

- `Taskfile.yml` and the task files under `tasks/`, so that every repository has
  the same `task` commands
- the CI workflows
- the docs site built with MkDocs, and the layout of `docs/`
- its own folder, `.rn-forge/kiln/`
- one fenced block in `AGENTS.md`, the instructions for AI coding agents. kiln
  owns the lines between its two markers, and you keep the rest of the file

A file kiln owns in this way is *managed*. You change it through kiln's
configuration, not by editing it, and kiln reports an edit made in place as
*drift*. Each managed file, or fenced block inside a shared file, has exactly
one owner, and that owner is kiln. Files such as `README.md` are written once
and are then yours. A task file for your own tasks, such as `tasks/self.yml`, is
yours too. [kiln's words](docs/guides/terms.md) explains each of these terms.

kiln is a developer tool, not a dependency of your code. Your repository records
which version of kiln it uses, the *pin*, as `[kiln] ref` in
`.rn-forge/kiln/config.toml`. `task` runs that version in an environment of its
own, so kiln's libraries never enter your lock file or clash with yours. CI runs
the same version through `task validate`, which checks your files against the
record of what kiln wrote, `.rn-forge/kiln/state.json`. CI never writes a
generated file ([ADR-0006](docs/adr/ADR-0006.md)).

kiln is free to use under the [MIT licence](LICENSE). There is no promise of
support, and things may change between versions.

## Get kiln

You need `uv` and `task` installed. To try kiln without installing it, create a
repository with one command:

```bash
uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@feature/v1" \
  kiln new ../my-repo --archetype python-tool --owner my-org --yes
```

To install it and keep using it:

```bash
uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@feature/v1" \
  kiln self install --ref feature/v1
source ~/.rn-forge/env.sh
kiln new ../my-repo --archetype python-tool --owner my-org --yes
```

`env.sh` puts `kiln` on your path. Add the `source` line to your shell's rc
file, before `compinit`. The install prints the line too.

`--owner` is the GitHub user or organization that will own the repository. In
the new repository, run `task setup` and `task validate`.
[Creating a repository](docs/runbooks/creating-a-repo.md) walks through the
choices and the details.

## Where to go next

- [The docs home](docs/index.md): where to start, whether you want to try kiln,
  use it, understand it or work on it
- [Using kiln](docs/guides/using-kiln.md): follow one repository through its
  first checks, a changed setting, a recovered file and an upgrade
- [Creating a repository](docs/runbooks/creating-a-repo.md): choose an archetype
  and generate it
- [The standard repository](docs/reference/standard-repo.md): the rules every
  generated repository is held to
- [Decisions](docs/adr/index.md): why the rules are what they are
- [The rn-forge workspace](docs/architecture/workspace.md): the components
  around kiln and how they depend on each other
- [Where the work stands](docs/specs/index.md): what is planned, built and
  released
- [Agent instructions](AGENTS.md): what AI coding agents follow here
- [docs/\_structure.md](docs/_structure.md): what belongs where in the docs

## Where kiln is

kiln renders every archetype in
[the catalogue](docs/reference/standard-repo.md#archetype-catalogue), except the
deferred `node-web-app`, and it renders itself. Release 1 ships when
`feature/v1` lands on `main`. Django support is deferred until a repository
needs it. The specs are [one epic per area](docs/specs/epics/index.md).

## Working on kiln

This repository is itself a `python-tool` that kiln generates.

- Run everything through `task`. `task validate` is the gate that must pass. It
  runs `task lint`, the type check, the tests and the docs build.
- Change `.rn-forge/kiln/config.toml` or a template, never a generated file.
- After you change what a managed file is generated from, the configuration or a
  template, run `task kiln:apply`. It rewrites the file and
  `.rn-forge/kiln/state.json`. If you edit a managed file in place instead,
  `task lint` fails with `has drifted from the committed state`.
- **A change to the standard is a template change.** Review it as the rendered
  files: run `task self:snapshots:update`, review the diff of
  `tests/fixtures/snapshots/`, and commit that diff with a line under
  `## [Unreleased]` in `CHANGELOG.md`
  ([how renders are reviewed](docs/reference/standard-repo.md#the-render-matrix)).
- The policy and docs checks are part of `kiln doctor`, and `task docs:generate`
  writes the parts of pages that kiln builds from your content. These checks
  ship with kiln, so no repository carries copies under `scripts/**`. A fix to
  a check arrives by moving the pin, not by editing every repository
  ([ADR-0006](docs/adr/ADR-0006.md)).

To prove that what kiln renders works, render every supported combination of
archetype and options and run each one's checks:

```bash
task self:golden:render && task self:golden:validate
```

### Conventions

- Python 3.14, a `src/` layout under the `rn_forge` namespace, pyright in strict
  mode, and ruff for lint and format.
- `tests/fixtures/**` holds the scaffold fixtures (`scaffold/`). This
  repository's ruff, pyright and pytest skip it.
- Docstrings describe the contract only: what it does, its arguments, what it
  returns and what it raises. Design reasons, history and ADR references
  belong in `docs/guides/`.
- Code comments explain a non-obvious *why*, such as an ordering that matters, a
  library quirk or a rejected alternative. Keep a comment shorter than the
  code beside it, and fix or delete it in the edit that changes that code.
  Straightforward code gets no comment.
