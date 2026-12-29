# docs-site

> **Replace this box.** Say in a short paragraph what this repository gives the
> people who use it, and why they would want it. A made-up weather project might
> write:
>
> *Raincheck Handbook holds the design and the decisions behind the Raincheck
> service. Read it before you change the service, or when you wonder why it
> works the way it does.*

## Using it

> **Replace this box.** Say where the site is published, and which page to read
> first. For example:
>
> *Read the handbook at `https://docs.raincheck.example`. If you are new here,
> start with "How a forecast becomes a warning".*

The rest of the documentation starts at [the docs home](docs/index.md).

## Working here

You need `uv` and `task`. After you clone the repository, install what it uses
and run its checks:

```bash
task setup
task validate
```

- Run everything through `task`, so that you use the same tools and settings as
  everyone else and as CI. `task validate` is the gate: the set of checks a
  change must pass. [Development](docs/guides/development.md) shows the
  everyday loop and what to do when a check fails.
- kiln, a tool that sets up repositories to one standard and keeps their shared
  files up to date, writes some of the files here. The first line of such a
  file says that it was generated. Do not edit one, because `task lint` fails
  on the edit. Change `.rn-forge/kiln/config.toml` and run `task kiln:apply`
  instead. The rules are in
  [.rn-forge/kiln/standard.md](.rn-forge/kiln/standard.md).
- [The specs](docs/specs/index.md) show what is planned, being built and
  finished.
- [The decisions](docs/adr/index.md) say why things are the way they are.

## Conventions

- Pages are Markdown under `docs/`. `task docs:build` builds the site with
  MkDocs in strict mode, so a broken link fails the build. There is no code to
  build or test.
