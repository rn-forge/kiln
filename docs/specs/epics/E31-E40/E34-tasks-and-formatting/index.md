# E34 — Tasks and formatting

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
| [F34.7 — Dev servers that run side by side](F34.7-dev-server-ports.md) | Active | release-1 | 2 New · 1 Closed |

<!-- END derived features -->

A generated repository is driven through `task`: a fixed set of root verbs that
call task files, each owned by the toolchain or concern whose work it does. One
gate, `task validate`, runs every check. `task sync` and `task clean` look after
the environments. Each file type has one formatter, in every archetype the type
occurs in, and a fresh render is already clean under it.

[Tasks](../../../../architecture/tasks.md) and
[Formatting](../../../../architecture/formatting.md) describe how these work.
The decisions are the task vocabulary ([ADR-0007](../../../../adr/ADR-0007.md)),
the formatter for each file type ([ADR-0021](../../../../adr/ADR-0021.md)) and
the `sync` and `clean` verbs ([ADR-0026](../../../../adr/ADR-0026.md)).
