# E33 — The generator: config, modules, render and apply

Whatever you ask kiln to do to a repository, it has to read what the repository
chose, work out which files that means, and write them without destroying
anything a person wrote. This part of kiln is that core, which every command
stands on. If it gets ownership wrong, someone loses work, or nobody can tell a
hand edit from an out-of-date file.

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-16 |
| **Closed Date** | 2026-12-25 |

Replaces: F4.2, F4.3, F4.8, F6.9, F16.4, F28.3, F28.4, F28.5, F28.7, F28.8,
F28.9, F30.3, F30.8, F30.9, F30.12

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F33.1 — The configuration file](F33.1-configuration.md) | Closed | release-1 | 5 Closed |
| [F33.2 — Modules and the composer](F33.2-modules-and-composer.md) | Closed | release-1 | 3 Closed |
| [F33.3 — Templates and what they render](F33.3-templates.md) | Closed | release-1 | 5 Closed |
| [F33.4 — Ownership and drift](F33.4-ownership-and-drift.md) | Closed | release-1 | 5 Closed |
| [F33.5 — Recovering a failed apply](F33.5-recovery.md) | Closed | release-1 | 3 Closed |
| [F33.6 — kiln generates itself](F33.6-self-hosting.md) | Closed | release-1 | 2 Closed |
| [F33.7 — One definition for each shared rule](F33.7-shared-definitions.md) | Closed | release-1 | 4 Closed |

<!-- END derived features -->

The core is the
[config file and its schema](../../../../architecture/generator.md#configuration),
the [modules and the composer](../../../../architecture/generator.md#modules)
that turn an archetype (a kind of repository) into files, the templates,
[ownership](../../../../architecture/generator.md#ownership) and drift (an edit
to something kiln owns), recovery of a failed apply, and kiln generating itself.

kiln is one distribution of modules ([ADR-0001](../../../../adr/ADR-0001.md)).
Rules about which package may import which keep the modules apart, with the
composer in a layer above them ([ADR-0030](../../../../adr/ADR-0030.md)). A file
is kiln's completely or not at all ([ADR-0003](../../../../adr/ADR-0003.md)), a
render reads only committed configuration
([ADR-0004](../../../../adr/ADR-0004.md)), and one footprint, the list of paths
about to be written, recovers a failed apply
([ADR-0029](../../../../adr/ADR-0029.md)).
