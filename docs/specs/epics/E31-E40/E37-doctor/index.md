# E37 — Doctor and checks

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-13 |
| **Closed Date** | 2026-12-10 |

Replaces: F4.1, F4.6, F23.7, F23.11

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F37.1 — The check registry and the ownership boundary](F37.1-check-registry-and-ownership.md) | Closed | release-1 | 5 Closed |
| [F37.2 — The doctor report](F37.2-doctor-report.md) | Closed | release-1 | 4 Closed |
| [F37.3 — Where doctor runs](F37.3-where-doctor-runs.md) | Closed | release-1 | 4 Closed |

<!-- END derived features -->

`kiln doctor` answers one question about a repository: does it still meet the
standard kiln renders it to. It runs one registry of checks, contributed by the
modules the archetype enables, and reports every finding in one place. A check
either guards a file or block kiln owns, or holds repository-owned content to a
rule the standard defines; content no rule covers is left alone
([ADR-0003](../../../../adr/ADR-0003.md)). The gate and CI run the pinned kiln
read-only ([ADR-0006](../../../../adr/ADR-0006.md)).

The standard states what the gate proves
([section 5](../../../../reference/standard-repo.md#5-what-task-validate-proves))
and what a full run adds
([section 6](../../../../reference/standard-repo.md#6-what-kiln-doctor-full-adds)).
This epic covers the registry, the report, the ownership boundary and the places
doctor runs.
