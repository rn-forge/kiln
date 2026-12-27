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

## The eleven root verbs

`setup`, `sync`, `validate`, `lint`, `format`, `typecheck`, `test`,
`test:coverage`, `build`, `clean`, `version` — plus the public `docs:build`,
`docs:serve`, `docs:generate`. Every other task is `internal: true` and exists
to be composed by a wrapper. That list is fixed by kiln ADR-0007, and kiln's
render tests hold every gate reachable from `validate`. `clean` removes the
installed environments too, so it asks first (`--yes` skips the question); run
`task setup` after it.

## After changing a generated file

Don't. Change `.rn-forge/kiln/config.toml` and run `task kiln:apply`. If you
edited one anyway, `task lint` will tell you which file drifted and from what.

## After adding a docs page

Run `task docs:generate` — `task lint` fails on a stale nav.
