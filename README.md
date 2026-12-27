# kiln

The rn-forge repository generator, and the canon it generates against.

kiln owns anything deterministic about a repository: the `.rn-forge/` umbrella,
`Taskfile.yml` and `tasks/**`, the docs tree and its MkDocs site, the workflows,
and kiln's fenced block in `AGENTS.md`, and seeds `README.md`. Every managed
file — or every fenced block inside a shared file — has exactly one owner, and
kiln is it.

**kiln is a developer tool, not a dependency.** A repository pins it as
`[kiln] ref` in `.rn-forge/kiln/config.toml`, and `task` runs that kiln outside
the repository's lock. CI runs that pinned kiln through `task validate` to check
the committed `.rn-forge/kiln/state.json` baseline. It never writes a generated
file ([ADR-0006](docs/adr/ADR-0006.md)).

## Get kiln

`uv` and `task` must be installed. Run kiln once, without installing it:

```bash
uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@feature/v1" \
  kiln new ../my-repo --archetype python-tool --owner my-org --yes
```

Or install it, then use it:

```bash
uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@feature/v1" \
  kiln self install --ref feature/v1
source ~/.rn-forge/env.sh
kiln new ../my-repo --archetype python-tool --owner my-org --yes
```

`env.sh` puts `kiln` on the path. The `source` line belongs in your shell's rc
file, before `compinit`; the install prints it too.

In the new repository, run `task setup` and then `task validate`; the details
are in [Creating a repository](docs/runbooks/creating-a-repo.md).

## Where kiln is

kiln renders every archetype in the catalogue, and itself. Release 1 ships when
`feature/v1` lands on `main`. Django is deferred until a repository needs it.
The specs are [one epic per area](docs/specs/epics/index.md).

```bash
task self:golden:render && task self:golden:validate
```

## Working here

- Run everything through `task`. `task validate` is the gate.
- **A standard change is a template change**, reviewed as the rendered cells
  (`task self:snapshots:update`, then review the diff of
  `tests/fixtures/snapshots/`), per the
  [render-matrix policy](docs/reference/standard-repo.md#the-render-matrix).
  The change commits its `task self:snapshots:update` diff and a line under
  `## [Unreleased]` in `CHANGELOG.md`.
- The policy and docs checks are `kiln doctor`, and `task docs:generate` writes
  the derived regions; no repo carries `scripts/**` for them
  ([ADR-0006](docs/adr/ADR-0006.md)).
- This repo generates its own skeleton: it is the `python-tool` archetype.
  Change `.rn-forge/kiln/config.toml` or a template, never a generated file.
- **After changing a managed file's source, run `kiln apply`.** It rewrites the
  file and `.rn-forge/kiln/state.json`; `task lint` fails with
  `has drifted from the committed state` on an edit in place.

## Conventions

- Python 3.14, `src/` layout under the `rn_forge` namespace, pyright strict,
  ruff for lint and format.
- `tests/fixtures/**` holds the scaffold fixtures (`scaffold/`), and is excluded
  from this repo's ruff, pyright and pytest.
- Docstrings describe the contract only (what, args, return, raises); no design
  justification, history, or ADR references — those belong in `docs/guides/`.
  Code comments explain a non-obvious *why* (an ordering that matters, a
  library quirk, a rejected alternative), stay shorter than the code they sit
  beside, and are fixed or deleted in the same edit that changes the code they
  describe. Straightforward code gets no comment at all.

## Documentation

- [Where the work stands](docs/specs/index.md) — the spec board and releases

- [The standard repository](docs/reference/standard-repo.md) — the normative
  text

- [Decisions](docs/adr/index.md) — the ADR log

- [The rn-forge workspace](docs/architecture/workspace.md) — components and
  graphs

- [Creating a repository](docs/runbooks/creating-a-repo.md)

- [Agent instructions](AGENTS.md) — what AI coding agents follow here

- [docs/\_structure.md](docs/_structure.md) — what belongs where in this tree
