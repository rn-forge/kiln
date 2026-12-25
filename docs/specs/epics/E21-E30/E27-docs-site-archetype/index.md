# E27 — The `docs-site` archetype

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-11 |
| **Closed Date** | 2026-12-11 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F27.1 — `kiln new --archetype docs-site` renders a docs-only repository](F27.1-docs-site-archetype.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

Closed 2026-12-11: the owner accepted F27.1's rendered `docs-site` repository,
and S27.1.1's gate passed.

Decision: [ADR-0025](../../../../adr/ADR-0025.md)

A repository whose product is its docs site, with no code, gets its own
archetype, `docs-site`. It has kiln's docs layout, formatting, gate and CI, but
nothing that builds or tests a package. [F27.1](F27.1-docs-site-archetype.md)
ships it.

The first adopter is a data-platform blueprint, written free-standing and moved
into a `kiln new --archetype docs-site` repository. Its work goes to Azure
DevOps later, which makes it the candidate for
[E8](../../E1-E10/E8-ado-provider/index.md) and for the `ado-boards-sync` idea.
