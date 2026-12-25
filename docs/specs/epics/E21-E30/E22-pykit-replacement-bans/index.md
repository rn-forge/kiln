# E22 — Bans from pykit's replacement map

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-06 |
| **Closed Date** | 2026-12-07 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F22.1 — Read and filter the map](F22.1-read-and-filter-the-map.md) | Closed | release-1 | 2 Closed |
| [F22.2 — Render the bans into pyproject.toml](F22.2-render-banned-api.md) | Closed | release-1 | 5 Closed |
| [F22.3 — rn-forge-deps warns on a replaced dependency](F22.3-deps-warning.md) | Closed | release-1 | 1 Closed |
| [F22.4 — kiln migrates its own code and turns the rule on](F22.4-kiln-adopts-the-bans.md) | Closed | release-1 | 3 Closed |
| [F22.5 — The document parsers are banned outright, and their contract retires](F22.5-document-parser-bans.md) | Closed | release-1 | 2 Closed |

<!-- END derived features -->

A repository calls pykit, not the library or stdlib module pykit already wraps.
pykit's packages (`rn-forge-commons`, `rn-forge-cli`, `rn-forge-tooling`) each
ship a replacement map, and kiln turns it into a lint rule: ruff's `TID251`
(`banned-api`) forbids each raw name whose replacement a released pykit ships,
and the message names the replacement. A consumer is held only to the pykit it
is guaranteed to have: an entry applies when the consumer's own declared floor
reaches the version that shipped it. `rn-forge-deps` warns on a direct
dependency that the map replaces. kiln migrates its own `src/` first and turns
the rule on here.

F22.1 to F22.3 build against fixture maps and need no pykit release; F22.4 needs
pykit's map and type re-exports released to pypi.org
([the pin](../../../index.md#upstream-pins)). F22.5 bans the document parsers as
whole modules, once pykit releases that, and retires kiln's import-linter
contract for them.

## Context

Found in a review of a consuming repository. The generated `.importlinter`
contract `frameworks-come-from-rn-forge` forbids only `typer`, `jinja2`,
`click`, `django` and `fastapi` (`_FORBIDDEN_FRAMEWORKS` in
`modules/python/artifacts.py`). A library or stdlib module that pykit wraps is
not forbidden, so a consumer can call it directly and rewrite boilerplate pykit
already holds, or plan a dependency on it, and nothing fails. `lint-imports`
sees imports only, never the `pyproject.toml` declarations.

- A consumer imported `rich.markup.escape` in three command modules, and a
  planning document proposed adding `tomlkit` as a new dependency although
  `rn-forge-commons` already depends on it and exposes `DocumentUtils`.
  Nothing in kiln caught either.
- The same consumer's process adapter used stdlib `subprocess` and
  `shutil.which`, a capability gap in pykit as much as a lint gap.
- kiln's own `src/` imports `subprocess` in 8 files, `shutil` in 8, `json` in 12
  and `tomllib` in 2. kiln already applies the principle to third-party
  parsers: its own `.importlinter` contract `documents-come-from-rn-forge`
  forbids `yaml`, `ruamel`, `tomlkit`, `markdown` and `markdown_it` in
  `rn_forge.kiln`, after an undeclared PyYAML shipped (F7.3).

### The principle

pykit owns a capability once it has written the boilerplate for it with sound
defaults. From then on a consumer calls pykit, not the raw module, so
application code stays short and every repository makes the same choices.

- **Covered means shipped.** A name is banned only once a released pykit has its
  replacement. The ban list grows with pykit releases, never ahead of them.
- **Native objects out.** A pykit wrapper returns the native object
  (`pathlib.Path`, a `tomlkit` document, a completed-process result, a `rich`
  renderable), so a consumer configures that object instead of importing the
  raw module.
- **Types re-exported.** pykit re-exports the types its wrappers return, so a
  consumer's annotations never need the banned import.
- **Base classes stay direct.** `pydantic`, `pathlib` and `io` stay allowed.
- **Scope.** io and file operations (`shutil`, writes, delete, backup), process
  work (`subprocess`, `shutil.which`), file formats (`json`, `tomllib`,
  `tomlkit`, `tomli_w`, `ruamel`, `yaml`, `xml.etree`), and the third-party
  libraries pykit wraps (`rich`, `dacite`, `verboselogs`, `httpx`, `stamina`,
  `purgatory`, `structlog`, `pythonjsonlogger`, `opentelemetry`, `markdown`,
  `markdown_it`, `pydantic_settings`). It applies to commons, cli and tooling.
  What a repository may not import is exactly what the map lists; this epic
  holds no list of its own.

### The replacement map

Each of `rn-forge-commons`, `rn-forge-cli` and `rn-forge-tooling` ships package
data `replaces.toml` at its import root: `rn_forge/commons/replaces.toml`,
`rn_forge/cli/replaces.toml`, `rn_forge/tooling/replaces.toml`. There is no
accessor; a reader uses `importlib.resources`.

```toml
schema = 1

[[replace]]
name = "shutil.rmtree"
use = "rn_forge.commons.fs.paths.PathUtils.delete"
since = "0.11.0"
```

- `name`: a dotted import name, a whole module (`tomlkit`) or a member
  (`rich.markup.escape`).
- `use`: the dotted path of the replacement.
- `since`: the version of this package that first shipped `use`.
- `distribution`: the PyPI distribution, third-party entries only; omitted for
  the stdlib.

An entry exists only for a shipped replacement; pykit tests that every `use` and
`name` resolves and `since` is not above the package's version.

### How kiln uses it

- kiln reads the three files from the commons, cli and tooling installed in its
  own environment.
- **Filter by the consumer's floor.** An entry applies only when the consumer's
  `pyproject.toml` declares the entry's rn-forge distribution with a lower
  bound at or above `since`. No declaration, no entries from that package. A
  ban never gets ahead of the pykit a consumer is guaranteed to have. If
  kiln's installed copy is older than the consumer's floor, some bans are
  missing, never premature.
- **One mechanism: ruff `banned-api`.** kiln renders `extend-select` with
  `TID251` and `[tool.ruff.lint.flake8-tidy-imports.banned-api]` into the
  consumer's `pyproject.toml`. `kiln apply` rewrites those keys after
  rendering, and `kiln doctor` fails when they are stale. It handles stdlib
  modules and single members, and its message names the replacement.
  import-linter is not used for the map, and the generated
  `frameworks-come-from-rn-forge` contract is unchanged.
- **Tests are exempt**: `TID251` joins the test per-file ignores.
- **Provider packages are exempt in their own repository.** kiln also generates
  pykit's own workspace, whose members are `rn-forge-commons`, `rn-forge-cli`
  and `rn-forge-tooling`; their source must use `subprocess`, `tomlkit` and
  the rest directly. A workspace member that is one of the three gets a
  `TID251` per-file ignore on its source directory; its sibling members do
  not.
- **Escape hatch**: `raw_imports` in the archetype's table, a list of
  repository-relative file globs that may import raw modules, such as a single
  process adapter. kiln renders each into ruff per-file ignores for `TID251`.
- **`rn-forge-deps` warns** on a direct `pyproject.toml` dependency on a
  third-party distribution the filtered map replaces. A warning, not an error:
  a repository may declare one only to pin its version.

## Considered and rejected

- **import-linter for the map.** It cannot ban a single stdlib member
  (`shutil.rmtree` while `pathlib` stays allowed) and its messages cannot name
  a replacement. Two mechanisms for one rule also double the escape hatches.
- **A hard-coded list in kiln beside its pin table.** Distribution names do not
  map mechanically to import names (`ruamel.yaml` is `ruamel`,
  `python-json-logger` is `pythonjsonlogger`), and a second copy drifts from
  pykit. The map is the contract, and pykit owns it.
- **Reading the map from the consumer's environment.** kiln runs in its own
  environment; the consumer's installed pykit can differ. The consumer's
  declared floor stands in for what it is guaranteed to have.
- **Banning a name before its replacement ships.** It would fail lint with no
  way to comply.
