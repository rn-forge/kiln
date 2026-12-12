# E24 — The releasing runbook

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-07 |
| **Closed Date** | 2026-12-11 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F24.1 — `task version` bumps a Python package](F24.1-version-bumps-in-python.md) | Closed | release-1 | 1 Closed |
| [F24.2 — The managed releasing runbook and its seeded companion](F24.2-the-releasing-runbook.md) | Closed | release-1 | 2 Closed |
| [F24.3 — pykit and ngkit adopt the runbook](F24.3-pykit-and-ngkit-adopt.md) | Closed | release-1 | 2 Closed |
| [F24.4 — `task version` writes the heading doctor checks](F24.4-task-version-writes-the-heading-doctor-checks.md) | Closed | release-1 | 2 Closed |
| [F24.5 — The runbook says how a release absorbs Dependabot updates](F24.5-the-runbook-absorbs-dependabot-updates.md) | Closed | release-1 | 2 Closed |

<!-- END derived features -->

kiln renders a managed releasing runbook, `docs/runbooks/releasing.md`, for each
`mkdocs`-profile repository that releases, and seeds a companion,
`docs/runbooks/releasing-repo.md`, for the repository's own release steps. First
the Python `version` verb gains the bump that
[ADR-0015](../../../../adr/ADR-0015.md) already says it has, so the runbook can
name one command for every archetype. pykit and ngkit then replace their
hand-written runbooks. The decision is [ADR-0023](../../../../adr/ADR-0023.md).

## Context

pykit's `docs/runbooks/releasing-packages.md` and ngkit's
`docs/runbooks/releasing.md` are hand-written pages of the same shape: how CI
tags, the steps before and after the merge, what to do when a release fails.
Both repeat behaviour kiln generates (`_release.yml`, `_verify-release.yml`,
`ci:release:state`, the `version` verb), and they drift from it: pykit's still
tells its reader to fill `security.md` by hand, which E21 replaced.

ngkit already has a kiln-generated `docs/architecture/release-pipeline.md`, so
kiln has the pipeline's facts at hand; what is missing is the procedure around
them.

## Considered and rejected

Each is recorded, with its failure, in [ADR-0023](../../../../adr/ADR-0023.md).

- Seeding the runbook once.
- Leaving releasing to each repository.
- A managed block inside a repo-owned page.
