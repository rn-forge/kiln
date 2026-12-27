# Development

Everything goes through `task`. Nobody — human, agent or CI — invokes `uv`,
`pytest`, `ruff`, `pyright`, `mkdocs` or `kiln` directly; `kiln doctor`'s
`ci-entrypoint` check fails the build if a workflow step does.

```bash
task setup       # sync the venv with the dev and docs groups
task validate    # the whole gate: lint, typecheck, test, docs build
task format      # ruff format + fix, in place
task docs:serve  # live docs on http://127.0.0.1:8080
```

## Scanning a branch on SonarCloud

`task sonar:local` runs `task test:coverage`, then scans the checked-out branch
on SonarCloud and waits for the quality gate. It exists only where `[ci] sonar`
is on.

```bash
task sonar:local -- --dry-run   # print the target and both commands, run nothing
SONAR_TOKEN=... task sonar:local
```

- It needs `SONAR_TOKEN` in the environment and `sonar-scanner` on `PATH`. kiln
  adds no dependency for the scanner; install it yourself.
- It refuses `main`, and takes sources, tests and the coverage report from
  `sonar-project.properties`, as the CI scan does.
- SonarCloud's plan may refuse to read a non-`main` branch's data, so awaiting
  the gate can fail even when the upload succeeds. The verb passes the
  scanner's failure through.
- The scan uploads the working tree, which may differ from every commit. It is
  not CI evidence; only the pull request's run is.

## This repo's own skeleton

kiln generates its own skeleton from `.rn-forge/kiln/config.toml` (the
`python-tool` archetype). Change the config or a template and run
`task kiln:apply`; never edit a generated file.

## Changing a template

1. Edit the template.

1. Run `task kiln:apply`, so this repository's own generated files match.

1. Run `task self:snapshots:update`, then read the snapshot diff.

1. Add a line under `## [Unreleased]` in `CHANGELOG.md`.

1. Run `task lint KILN_DOCTOR_FULL=1`.

`task self:golden:render` and `task self:golden:validate` render each archetype
in full and run its gate.

## The gate, in full

`task validate` runs `lint`, `typecheck`, `test` and `docs:build`, in that
order. `lint` runs, in order:

- ruff lint and format check (`python:lint`);
- the import contracts (`python:lint:imports`);
- the Markdown, TOML and YAML format checks (`quality:lint:markdown`,
  `quality:lint:toml`, `quality:lint:yaml`);
- kiln's own checks (`kiln:doctor`);
- workflow security (`ci:lint:workflows`);
- dependency vulnerabilities and licences (`python:lint:audit`,
  `python:lint:licenses`);
- this repository's changelog and decision record checks (`self:lint:changelog`,
  `self:lint:adrs`).

kiln runs from this repository's own environment, not from the dev group, so
`task setup` is all a cold clone needs.

Some of those are easy to trip by accident:

- **`kiln:doctor`'s `generated` check** compares every managed file against
  `.rn-forge/kiln/state.json`, the baseline `task kiln:apply` writes.
- **`quality:lint:markdown`** runs mdformat over the files git lists — tracked
  and untracked, less what `.gitignore` ignores — so it must run from a git
  repository's root. `.mdformat.toml`'s `exclude` exempts files git does list.
  `.rn-forge/kiln/standard.md` is excluded on ownership grounds, not style: a
  formatter rewriting a kiln-owned file is two owners writing the same bytes.
- **`quality:lint:toml`** runs taplo over the same git file list, with
  `.taplo.toml`'s `exclude` for files git lists but the repo does not format.
  A repository created before this check adopts it by adding `taplo` to its
  dev group, then running `task kiln:apply` and `task format`.
