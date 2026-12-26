# E35 — CI

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-16 |
| **Closed Date** | 2026-12-25 |

Replaces: F4.11, F6.3, F6.4, F6.7, F6.8, F6.10, F9.1, F9.3, F9.4, F9.6, F9.11,
F15.1, F15.2, F15.3, F15.4, F15.6, F15.7, F15.8, F15.9, F15.10, F25.1, F25.2,
F25.3, F30.4, F30.11, F30.13, F30.14

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F35.1 — One workflow and its stages](F35.1-one-workflow-and-its-stages.md) | Closed | release-1 | 5 Closed |
| [F35.2 — The check registry and the dependency checks](F35.2-the-check-registry-and-dependency-checks.md) | Closed | release-1 | 4 Closed |
| [F35.3 — Workflow and supply-chain security](F35.3-workflow-and-supply-chain-security.md) | Closed | release-1 | 5 Closed |
| [F35.4 — Extending the generated CI by reference](F35.4-extending-the-generated-ci.md) | Closed | release-1 | 4 Closed |
| [F35.5 — The kiln-devops planner](F35.5-the-kiln-devops-planner.md) | Closed | release-1 | 4 Closed |
| [F35.6 — What a Python run selects and tests](F35.6-what-a-python-run-selects-and-tests.md) | Closed | release-1 | 5 Closed |
| [F35.7 — Coverage and the Sonar gate](F35.7-coverage-and-the-sonar-gate.md) | Closed | release-1 | 4 Closed |
| [F35.8 — CI for a Node library](F35.8-node-library-ci.md) | Closed | release-1 | 7 Closed |
| [F35.9 — Publishing from CI](F35.9-publishing-from-ci.md) | Closed | release-1 | 5 Closed |

<!-- END derived features -->

kiln generates a repository's CI and checks that it stays generated. Every
archetype follows one contract: the same triggers, stages, barrier before
release and single required check, with only the tool under each `task`
differing ([ADR-0016](../../../../adr/ADR-0016.md)). CI runs the committed
workflows read-only, with kiln at the commit the repository pins
([ADR-0006](../../../../adr/ADR-0006.md)), and the logic a workflow cannot hold
lives in `kiln-devops` ([ADR-0017](../../../../adr/ADR-0017.md)).

[CI](../../../../architecture/ci.md) explains how the stages, checks and
extension points work. This epic records what was promised in each part and why.
