# E39 — Dependencies and the architecture baseline

Repositories kiln makes share code through two sets of rn-forge libraries:
*pykit* for Python and *ngkit* for Angular. Shared code brings its own
questions. Which versions does a repository take, and who raises them? When does
product code call the library, and when the raw module underneath it? How is
that code laid out? Before there was one answer, two products copied the shared
code instead, and their command lines and dependency versions drifted apart
([ADR-0002](../../../../adr/ADR-0002.md)).

This epic settles those questions. Where a repository needs rn-forge libraries,
kiln writes the first requirements and then leaves them to the repository. It
says where the version lives. Python repositories also get import rules that
fail `task lint` when code strays, and short records that state how product code
is designed. Node libraries and docs sites get neither. The shared mechanisms
stay in the libraries, and the rules about repositories stay in kiln.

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

[F39.1](F39.1-kiln-on-pykit.md) covers what kiln itself takes from pykit. For a
repository's own dependencies, [F39.2](F39.2-repository-dependencies.md) says
what kiln writes into the manifests and who owns it afterwards, and
[F39.3](F39.3-one-version.md) says where the version lives. The *import
boundary*, the rules on what product code may import, has two halves:
[F39.4](F39.4-replacement-bans.md) bans the raw modules pykit replaces, and
[F39.5](F39.5-import-contracts.md) sets which package may import which.
[F39.6](F39.6-architecture-baseline.md) covers the architecture records.

Three decisions stand behind these features:

- An rn-forge requirement for Python is a version range from PyPI, the public
  Python registry, and the repository owns it
  ([ADR-0018](../../../../adr/ADR-0018.md)).
- In a library workspace, a repository that publishes several packages, a
  requirement on one of its own packages is exempt from these dependency rules
  ([ADR-0014](../../../../adr/ADR-0014.md)).
- The architecture records and their import contracts fix the design of product
  code ([ADR-0010](../../../../adr/ADR-0010.md)).

To read how this works today, start with
[rn-forge versions](../../../../architecture/workspace.md#rn-forge-versions) and
[the architecture baseline](../../../../architecture/generator.md#the-architecture-baseline).
