# E39 — Dependencies and the architecture baseline

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-15 |
| **Closed Date** | 2026-12-26 |

Replaces: F3.2, F4.7, F7.1, F7.3, F7.5, F7.12, F9.9, F9.10, F9.12, F12.1, F12.2,
F12.3, F22.1, F22.2, F22.3, F22.4, F22.5, F28.11, F30.6

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F39.1 — kiln on the rn-forge libraries](F39.1-kiln-on-pykit.md) | Closed | release-1 | 2 Closed |
| [F39.2 — A repository's rn-forge dependencies](F39.2-repository-dependencies.md) | Closed | release-1 | 5 Closed |
| [F39.3 — One version, on the package that ships](F39.3-one-version.md) | Closed | release-1 | 3 Closed |
| [F39.4 — Modules that pykit replaces are banned](F39.4-replacement-bans.md) | Closed | release-1 | 4 Closed |
| [F39.5 — Import contracts](F39.5-import-contracts.md) | Closed | release-1 | 4 Closed |
| [F39.6 — The architecture baseline](F39.6-architecture-baseline.md) | Closed | release-1 | 4 Closed |

<!-- END derived features -->

A repository kiln renders is built on rn-forge libraries, takes their versions
from the package registries, and keeps to boundaries that fail when code strays.
This epic covers what kiln itself takes from pykit, what it writes into a
repository's manifests and who owns it afterwards, where a repository's version
lives, the two halves of the import boundary, and the architecture records.

kiln consumes shared mechanisms from the libraries and keeps repository policy
to itself ([ADR-0002](../../../../adr/ADR-0002.md)). rn-forge requirements are
ranges from PyPI that a repository owns
([ADR-0018](../../../../adr/ADR-0018.md)); a library workspace's own members are
outside that contract ([ADR-0014](../../../../adr/ADR-0014.md)). The records and
their contracts fix the design of product code
([ADR-0010](../../../../adr/ADR-0010.md)). The
[workspace page](../../../../architecture/workspace.md#rn-forge-versions) and
the
[generator page](../../../../architecture/generator.md#the-architecture-baseline)
say how this works.
