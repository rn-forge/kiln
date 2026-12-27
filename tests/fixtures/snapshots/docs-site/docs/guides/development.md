# Development

Everything goes through `task`. Nobody — human, agent or CI — invokes `uv`,
`mkdocs` or `kiln` directly; `kiln doctor`'s `ci-entrypoint` check fails the
build if a workflow step does.

```bash
task setup       # install the docs tooling
task validate    # the whole gate: lint, docs build
task format      # Markdown, TOML and YAML, in place
task docs:serve  # live docs on http://127.0.0.1:8080
```

## The seven root verbs

`setup`, `sync`, `validate`, `lint`, `format`, `build`, `clean` — plus the
public `docs:build`, `docs:serve`, `docs:generate`. There is no code, so
`typecheck`, `test`, `test:coverage` and `version` are not rendered. Every other
task is `internal: true` and exists to be composed by a wrapper, and kiln's
render tests hold every gate reachable from `validate`. `clean` removes the
installed environments too, so it asks first (`--yes` skips the question); run
`task setup` after it.

## After changing a generated file

Don't. Change `.rn-forge/kiln/config.toml` and run `task kiln:apply`. If you
edited one anyway, `task lint` will tell you which file drifted and from what.

## After adding a docs page

Run `task docs:generate` — `task lint` fails on a stale nav.
