# python-lib

> **Replace this box.** Say in a short paragraph what this repository gives the
> people who use it, and why they would want it. A made-up weather project might
> write:
>
> *Raincheck is a set of Python packages for programs that depend on the
> weather. `raincheck-forecast` fetches a forecast, and `raincheck-alerts`
> decides whether it is worth warning someone.*

## Using it

> **Replace this box.** Show the shortest way to try it, and what the reader
> should see. Start with how to install or open it. For example:
>
> ```python
> from raincheck_forecast import forecast
>
> print(forecast("Oslo").summary)  # Rain from 14:00
> ```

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

- Python code is for Python 3.14, in a `src/` layout. pyright checks it in
  strict mode, and ruff lints and formats it.
