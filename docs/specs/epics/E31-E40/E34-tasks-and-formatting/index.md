# E34 — Tasks and formatting

People who work in several repositories should not have to learn each one again.
If every repository invented its own commands, you, an agent and CI would each
have to find out how to test it before doing anything else. If each formatted
its files in its own way, no file that kiln writes into all of them could be
clean everywhere.

This part of kiln settles both. You drive every repository kiln generates
through one program, `task`, with a small fixed set of commands called *root
verbs*, such as `task test` and `task lint`. One of them, `task validate`, is
the gate: it runs every check that must pass before work moves on. Each file
type that kiln formats has one formatter, whatever the *archetype* (the kind of
repository), and what kiln writes is already clean under it.

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-09-16 |

Replaces: F4.10, F4.12, F17.1, F17.2, F17.3, F17.4, F17.5, F19.1

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F34.1 — The task surface](F34.1-the-task-surface.md) | Closed | release-1 | 5 Closed |
| [F34.2 — Extending the task surface](F34.2-extending-the-task-surface.md) | Closed | release-1 | 3 Closed |
| [F34.3 — The gate](F34.3-the-gate.md) | Closed | release-1 | 4 Closed |
| [F34.4 — sync and clean](F34.4-sync-and-clean.md) | Closed | release-1 | 4 Closed |
| [F34.5 — One formatter for each file type](F34.5-one-formatter-for-each-file-type.md) | Closed | release-1 | 4 Closed |
| [F34.6 — A fast gate](F34.6-a-fast-gate.md) | Closed | release-1 | 6 Closed |
| [F34.7 — Dev servers that run side by side](F34.7-dev-server-ports.md) | Active | release-1 | 3 Closed |
| [F34.8 — Upgrading one locked package](F34.8-upgrading-one-package.md) | Closed | release-1 | 1 Closed |
| [F34.9 — ruff checks `scripts/` too](F34.9-ruff-checks-scripts.md) | Closed | release-1 | 1 Closed |
| [F34.10 — A gate you can run for every story](F34.10-a-gate-for-every-story.md) | Active | release-1 | 1 New · 7 Closed |
| [F34.11 — Run kiln's checks on their own](F34.11-kilns-checks-on-their-own.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

The features, in order:

- [F34.1](F34.1-the-task-surface.md) fixes the commands, and says which file
  holds the work behind each one.
- [F34.2](F34.2-extending-the-task-surface.md) lets a repository add to those
  commands without editing a file kiln owns.
- [F34.3](F34.3-the-gate.md) makes sure `task validate` cannot quietly lose a
  check.
- [F34.4](F34.4-sync-and-clean.md) looks after what is installed: `task sync`
  brings it up to date and `task clean` removes it.
- [F34.5](F34.5-one-formatter-for-each-file-type.md) chooses the formatter for
  each file type.
- [F34.6](F34.6-a-fast-gate.md) keeps the gate short enough that people run it.
- [F34.7](F34.7-dev-server-ports.md) gives each repository its own ports, so
  that two apps can run on one machine.
- [F34.8](F34.8-upgrading-one-package.md) adds a command that upgrades one
  package, for when the audit finds a vulnerable one.
- [F34.9](F34.9-ruff-checks-scripts.md) makes ruff check `scripts/` as well as
  `src` and `tests`.
- [F34.10](F34.10-a-gate-for-every-story.md) makes kiln's slowest tests cheaper
  and adds a quick form of the gate, to run while you work.
- [F34.11](F34.11-kilns-checks-on-their-own.md) lets you run kiln's own checks
  without the rest of `task lint`.

[Tasks](../../../../architecture/tasks.md) and
[Formatting](../../../../architecture/formatting.md) describe how these work
today. Three decisions stand behind them: the task vocabulary
([ADR-0007](../../../../adr/ADR-0007.md)), the formatter for each file type
([ADR-0021](../../../../adr/ADR-0021.md)) and the `sync` and `clean` verbs
([ADR-0026](../../../../adr/ADR-0026.md)).
