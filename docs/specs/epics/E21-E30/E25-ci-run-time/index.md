# E25 — CI run time

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-09 |
| **Closed Date** | 2026-12-20 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F25.1 — `sonar` skips a change that touches only `docs/`](F25.1-sonar-skips-docs-only-changes.md) | Closed | release-1 | 1 Closed |
| [F25.2 — A change only to documentation runs no package tests, smoke or scan, on every archetype](F25.2-docs-only-changes-run-no-tests.md) | Closed | release-1 | 4 Closed |
| [F25.3 — `sonar` reuses the coverage the test jobs measured](F25.3-sonar-reuses-coverage.md) | Closed | release-1 | 3 Closed |

<!-- END derived features -->

A `ci.yml` run does no work its changes cannot affect. The first case is the
`sonar` job on a change that touches only `docs/`
([F25.1](F25.1-sonar-skips-docs-only-changes.md)). The second widens that change
to every documentation file, `mkdocs.yml` and the top-level Markdown included,
and skips the tests, smoke checks and opted-in repository jobs for it too, on
`node-lib` as well ([F25.2](F25.2-docs-only-changes-run-no-tests.md)). The third
stops `sonar` running the tests again: it reuses the coverage the test jobs
measured ([F25.3](F25.3-sonar-reuses-coverage.md)).
