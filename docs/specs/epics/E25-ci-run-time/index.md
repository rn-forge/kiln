# E25 — CI run time

|  |  |
| -- | -- |
| **State** | New |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F25.1 — `sonar` skips a change that touches only `docs/`](F25.1-sonar-skips-docs-only-changes.md) | New | release-1 | 1 New |

<!-- END derived features -->

A `ci.yml` run does no work its changes cannot affect. The first case is the
`sonar` job on a change that touches only `docs/`
([F25.1](F25.1-sonar-skips-docs-only-changes.md)).
