# E31 — Archetypes

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-15 |
| **Closed Date** | 2026-12-25 |

Replaces: F3.3, F4.9, F5.1, F5.2, F5.3, F5.5, F5.6, F6.1, F9.2, F9.8, F19.4,
F23.9, F27.1, F28.6, F29.1, F29.2, F30.7

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F31.1 — The archetype catalogue and its selectors](F31.1-catalogue-and-selectors.md) | Closed | release-1 | 6 Closed |
| [F31.2 — A new Python repository](F31.2-new-python-repository.md) | Closed | release-1 | 4 Closed |
| [F31.3 — A new web repository](F31.3-web-repository.md) | Closed | release-1 | 4 Closed |
| [F31.4 — One node scaffold](F31.4-one-node-scaffold.md) | Closed | release-1 | 4 Closed |
| [F31.5 — Internal packages in applications](F31.5-internal-packages.md) | Closed | release-1 | 4 Closed |
| [F31.6 — Hosting an existing library workspace](F31.6-hosting-a-library-workspace.md) | Closed | release-1 | 3 Closed |

<!-- END derived features -->

An archetype says what shape a repository has: its layout, its toolchain, its
release model and what it depends on. This epic covers the shapes kiln ships,
the flags that pick an implementation inside a shape, what `kiln new` writes as
a starting point for each, and the internal packages an application can carry.

[ADR-0005](../../../../adr/ADR-0005.md) decides that archetypes define topology
and flags form independent dimensions. [ADR-0025](../../../../adr/ADR-0025.md)
decides the archetype for a repository with no code. The
[generator page](../../../../architecture/generator.md#archetypes-and-flags)
says how a manifest and the flags reach the output.
