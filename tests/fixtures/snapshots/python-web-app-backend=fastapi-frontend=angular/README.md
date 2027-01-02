# python-web-app-backend-fastapi-frontend-angular

> **Replace this box.** Say in a short paragraph what this repository gives the
> people who use it, and why they would want it. A made-up weather project might
> write:
>
> *Raincheck tells you each morning whether to take an umbrella. It reads the
> forecast for your street, not for the whole city.*

## Using it

> **Replace this box.** Show the shortest way to try it, and what the reader
> should see. Start with how to install or open it. For example:
>
> *Open `https://raincheck.example`, enter your street and press Check. You see
> "Take an umbrella" or "Leave it at home".*

The rest of the documentation starts at [the docs home](docs/index.md).

## Working here

You need `uv`, `task`, `pnpm` and the version of Node that `.nvmrc` names. After
you clone the repository, install what it uses and run its checks:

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

## Running the API

`task dev` starts the API and the frontend together, and Ctrl-C stops both. To
run only the frontend, use `task web:dev`. `task --list` names the port each one
uses.

`task api:dev` serves
`apps/api/src/python_web_app_backend_fastapi_frontend_angular_api/app.py`, which
defines the ASGI application as `app`. `kiln new` created it with a small router
and a test. Both are yours to change, and kiln never touches them again.

The smallest `app.py` that works uses `rn-forge-fastapi`'s standard application:

```python
from rn_forge.fastapi import AppConfig, FastApiApp

app = FastApiApp(AppConfig())
```

## Conventions

- Python code is for Python 3.14, in a `src/` layout. pyright checks it in
  strict mode, and ruff lints and formats it.
- The frontend uses Node 24, pnpm and Nx, with Angular, ESLint and Vitest.
