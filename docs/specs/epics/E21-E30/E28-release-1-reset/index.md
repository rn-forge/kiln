# E28 — The release-1 reset

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-12 |
| **Closed Date** | 2026-12-20 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F28.1 — Committed render snapshots](F28.1-render-snapshots.md) | Closed | release-1 | 2 Closed |
| [F28.2 — Migrations in one package](F28.2-migrations-package.md) | Closed | release-1 | 2 Closed |
| [F28.3 — Shared constants and utilities](F28.3-constants-and-utilities.md) | Closed | release-1 | 4 Closed |
| [F28.4 — A static config schema and a sparse `config.toml`](F28.4-static-schema-sparse-config.md) | Closed | release-1 | 4 Closed |
| [F28.5 — The `[archetype]` table, flattened](F28.5-flat-archetype-table.md) | Closed | release-1 | 2 Closed · 1 Removed |
| [F28.6 — Archetype capabilities in the manifest](F28.6-archetype-capabilities.md) | Closed | release-1 | 3 Closed |
| [F28.7 — Each module owns the tooling it needs](F28.7-module-tooling.md) | Closed | release-1 | 2 Closed |
| [F28.8 — Templates composed from parts](F28.8-templates-from-parts.md) | Closed | release-1 | 4 Closed |
| [F28.9 — Options no repository sets, removed](F28.9-unused-options-removed.md) | Closed | release-1 | 3 Closed |
| [F28.10 — A test suite that follows the code](F28.10-tests-follow-the-code.md) | Closed | release-1 | 4 Closed |
| [F28.11 — One version, on the package that ships](F28.11-one-version-per-shipped-package.md) | Closed | release-1 | 1 Closed |
| [F28.12 — No-package repositories carry no Python tooling, old ones included](F28.12-no-package-docs-and-migration.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

Resets the structures that grew story by story while pykit, ngkit, macsetup,
agentkit, apollo, shkit and the web apps adopted kiln, before release 1 is cut.
Where it changes the config schema it does so now, while that is cheap. The rest
keeps behaviour, proved by committed render snapshots
([F28.1](F28.1-render-snapshots.md)). It acts on the code review of 2026-12-12
and the owner's replies of the same day.

### The order

```text
F28.1 snapshots ─→ F28.2 migrations package ─→ F28.3 constants and utilities
  ─→ F28.4 static schema, sparse config ─→ F28.5 flat [archetype] table
  ─→ F28.6 archetype capabilities ─→ F28.7 module tooling
  ─→ F28.8 templates from parts ─→ F28.9 unused options removed
  ─→ F28.10 a test suite that follows the code
```

[F28.11](F28.11-one-version-per-shipped-package.md) needs only F28.1 and can
land anywhere after it.

F28.1 comes first, so every later refactor is proved byte-identical, or shows
its change as a reviewed snapshot diff. F28.2 comes before the config changes,
so the conversions they need land in the migrations package. E28 lands before
[F18.3](../../E11-E20/E18-kiln-simplification/F18.3-area-epics.md), so that
F18.3's area epics describe the reset code.

### What the review measured (2026-12-12)

| Measure | Value |
| -- | -- |
| Source and tests | 17,019 lines of Python in `src/`, 112 template files; 39,210 lines of tests, 2,219 test functions |
| Archetype-name literals | 61 in 21 source files; 1,098 in tests |
| Template conditionals | `ci.yml.j2` 70, `tasks/python.yml.j2` 54, `Taskfile.yml.j2` 51, `standard.md.j2` 76 |
| Config keys no adopter sets | `[source]`, `ci.provider = "ado"`, `docs.profile` other than `mkdocs`, `docs.external_url`, `ci.hooks.docs`, `ci.sonar_organization`, `admin_ui` (14 configs read) |
| Version parsers | six, three of them hand-rolled regex beside `packaging` |
| Duplicate tests | `test_task_layout_accepts_the_rendered_files` in six files; eight exact-body groups |

## Considered and rejected

- **`lifecycle` as a capability any archetype can take.** The owner keeps
  `python-tool` as the archetype that installs itself and retires the
  `repository.lifecycle` flag (2026-12-12;
  [S28.9.2](F28.9-unused-options-removed.md#s2892-the-lifecycle-flag-is-retired)).
  A web app that also installs as a local tool needs pykit's tool install to
  take a workspace member and a prebuilt wheel first, so it is revisited only
  when a repository needs it.

- **Removing `tasks.command_overrides` and `release_group = "independent"`.**
  The owner keeps both (2026-12-12): overrides will be needed soon, and
  independent releases are ngkit's to take up.

- **Removing react, svelte, django or `python-web-api`.** The owner keeps every
  shape (2026-12-12). [F28.6](F28.6-archetype-capabilities.md) makes them
  table entries, not branches.

- **Removing `release-evidence` and `umbrella-release`.** Both are shipped
  security controls (E21), and pykit turns on `umbrella-release`.

- **Moving `kiln-devops integration` to `docker compose`.** pykit's members use
  its postgres, redis and keycloak services; replacing it is not a reset.

- **Deleting the epic-range migration now.** rn-forge/macsetup, apollo,
  spendlens, phototidy and twinpath still have flat epic folders.
  [F28.2](F28.2-migrations-package.md) makes its later removal a file delete.

## Open questions

- **ngkit's release group.** kiln keeps `fixed` and `independent`. If ngkit
  moves to `independent`, kiln's ngkit range moves (`modules/node/ranges.py`,
  one `NGKIT_VERSION` today) must track a version per package. The decision is
  ngkit's, not this epic's.

F28.12 reopened the epic on 2026-12-20: F28.7's no-package tooling, finished for
repositories rendered before it.
