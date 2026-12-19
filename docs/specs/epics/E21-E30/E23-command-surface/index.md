# E23 — Command surface

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-06 |
| **Closed Date** | 2026-12-19 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F23.1 — One command shape](F23.1-one-command-shape.md) | Closed | release-1 | 4 Closed |
| [F23.2 — `kiln new` asks for what it needs](F23.2-new-asks.md) | Closed | release-1 | 1 Closed |
| [F23.3 — `kiln configure` walks the config schema](F23.3-configure.md) | Closed | release-1 | 1 Closed |
| [F23.4 — `--version` on kiln and the CLIs it generates](F23.4-version-flag.md) | Closed | release-1 | 1 Closed |
| [F23.5 — `kiln apply` asks what to overwrite](F23.5-apply-asks-what-to-overwrite.md) | Closed | release-1 | 2 Closed |
| [F23.6 — `kiln new` asks with menus](F23.6-new-asks-with-menus.md) | Closed | release-1 | 1 Closed |
| [F23.7 — Doctor's JSON carries every finding field](F23.7-doctor-json-carries-every-finding-field.md) | Closed | release-1 | 2 Closed |
| [F23.8 — kiln's CLI takes root and subcommand options through the command context](F23.8-options-through-the-command-context.md) | Closed | release-1 | 1 Closed |
| [F23.9 — Extension keys reach generated tools](F23.9-extension-keys-reach-generated-tools.md) | Closed | release-1 | 3 Closed |
| [F23.10 — `kiln apply` refreshes config.toml's comments](F23.10-apply-refreshes-config-comments.md) | Closed | release-1 | 2 Closed |
| [F23.11 — The standard names every doctor check, without a count](F23.11-the-standard-names-every-check.md) | Closed | release-1 | 1 Closed |
| [F23.12 — `kiln apply` drops a removed key's provenance](F23.12-apply-prunes-removed-config-keys.md) | Closed | release-1 | 1 Closed |
| [F23.13 — `kiln upgrade` reconciles the way `kiln apply` does](F23.13-upgrade-reconciles-as-apply-does.md) | Closed | release-1 | 2 Closed |
| [F23.14 — `kiln upgrade` survives the epic relink](F23.14-upgrade-survives-the-epic-relink.md) | Closed | release-1 | 2 Closed |

<!-- END derived features -->

kiln's commands grew one at a time, and three things now overlap: three
different upgrades (`config-upgrade`, `repo-upgrade`, `self upgrade`), two names
for one job (`config-update` and `config-upgrade`), and hyphens standing in for
groups (`docs-generate`, `repo-upgrade`). This epic gives the commands one shape
([ADR-0022](../../../../adr/ADR-0022.md)): the root commands act on the
repository kiln runs in, `self` acts on the installed tool, and each question
has one command. It also lets a person answer questions instead of typing flags:
`kiln new` asks for what it needs on a terminal, and `kiln configure` walks the
full config schema inside a repository.

```text
kiln --version                         # prints kiln <version>
kiln new DIR [--archetype …]           # asks for a missing value on a terminal
kiln apply [--dry-run] [--force-all]   # renders config.toml; asks per blocking file on a terminal
kiln diff [PATH…]                      # unified diff against a fresh render, as git diff
kiln diff --old OLD                    # cutover inventory against another checkout; no paths
kiln doctor [PATH…] [--full] [--all]   # is anything wrong
kiln configure [PREFIX]                # walks the config schema, previews, applies
kiln upgrade [REF] [--pin-only] [--show] [--force]
kiln generate package NAME | docs [PATH]
kiln prompt [NAME]
kiln self install|upgrade|uninstall|cleanup|status|doctor
```

Removed, with no aliases: `config-update`, `config-upgrade`, `pin`,
`repo-upgrade` (kept only as a hidden launcher entry), `docs-generate`,
`version` (the root `--version` flag and `self status` print it) and
`diff --artifact`. The repository's `task` verbs keep their names.
