# E40 — Releases

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-10-14 |
| **Closed Date** | 2026-12-11 |

Replaces: F6.11, F6.12, F7.6, F7.11, F9.5, F9.7, F15.5, F21.1, F21.2, F24.1,
F24.2, F24.3, F24.4, F24.5

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F40.1 — Versioning and changelogs](F40.1-versioning-and-changelogs.md) | Closed | release-1 | 4 Closed |
| [F40.2 — Publishing to PyPI](F40.2-publishing-to-pypi.md) | Closed | release-1 | 4 Closed |
| [F40.3 — Releasing a node library](F40.3-releasing-a-node-library.md) | Closed | release-1 | 2 Closed |
| [F40.4 — The umbrella release](F40.4-the-umbrella-release.md) | Closed | release-1 | 2 Closed |
| [F40.5 — Security evidence for a release](F40.5-security-evidence.md) | Closed | release-1 | 4 Closed |
| [F40.6 — The releasing runbook and Dependabot](F40.6-the-releasing-runbook.md) | Closed | release-1 | 3 Closed |

<!-- END derived features -->

This area is how a repository versions, publishes and records a release. A
version is bumped in a pull request, its notes are written by hand, and a push
to the default branch publishes it ([ADR-0016](../../../../adr/ADR-0016.md)): to
a GitHub Release, to PyPI or to npm, as `[ci] release` says
([ADR-0006](../../../../adr/ADR-0006.md)). A `node-lib` releases its libraries
as one group by default ([ADR-0015](../../../../adr/ADR-0015.md)). A repository
may also publish one GitHub Release per shipped release page, record the result
of its security controls for a release, and gets a runbook for all of it
([ADR-0023](../../../../adr/ADR-0023.md)).

[CI](../../../../architecture/ci.md) explains how the release stages work and
how a release is decided. This epic records what was promised and why.
