# kiln

The rn-forge repository generator, and the canon it generates against.

kiln owns anything deterministic about a repository: the `.rn-forge/` umbrella,
`Taskfile.yml` and `tasks/**`, the docs tree and its MkDocs site, the workflows,
and kiln's fenced block in `AGENTS.md`, and seeds `README.md`, `CLAUDE.md` and
`AGENTS.md`. Every managed file — or every fenced block inside a shared file —
has exactly one owner, and kiln is it.

**kiln is a developer tool, and a pinned dev dependency of every repo it
generates.** CI runs that pinned kiln through `task validate` to check the
committed `.rn-forge/kiln/state.json` baseline. It never writes a generated file
([ADR-0006](docs/adr/ADR-0006.md)).

```bash
kiln new ../my-repo --archetype python-tool --yes
kiln apply
kiln doctor
```

## Where kiln is

Working towards [release 1](docs/releases/R1-R10/release-1/index.md). The canon
and the rendered archetype cells match pykit's `feature/upgrade` branch, tool
lifecycle surface included (E1–E3, done 2026-09-15). The
[shared CLI integration](docs/specs/epics/E1-E10/E3-realign-goldens-and-canon/index.md#shared-cli-design)
was proven by the hand-authored golden repos, which have since left git. E4's
render-free checks, module contract, config manager, apply cycle and concern
modules exist, and so does the render matrix. E5's FastAPI and Angular cells
pass their own gates in it. What is left is proving them from a clean clone, the
owner's approval, and a first real project. Django is deferred until a real
repository needs it. The order is deliberate — templates reviewed as templates
are how the fleet ended up with four divergent pipelines, so the standard is
reviewed as complete runnable repositories.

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
