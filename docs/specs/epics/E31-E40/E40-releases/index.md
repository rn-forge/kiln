# E40 — Releases

Publishing a version is hard to take back, because people start to depend on it
at once. They need to know what changed. As the maintainer, you need the same
steps every time and a record of what was checked. If each repository worked
this out alone, each would write nearly the same release steps, and they would
go stale whenever the pipeline changed.

So kiln gives every repository that releases one way to do it. You write the
notes by hand and raise the version in a pull request. A push to the default
branch then publishes that version once every check has passed
([ADR-0016](../../../../adr/ADR-0016.md)). The `[ci] release` key in
`.rn-forge/kiln/config.toml` says where it goes: to a GitHub Release alone, or
also to PyPI or npm, the public package indexes for Python and Node
([ADR-0006](../../../../adr/ADR-0006.md)).

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-10-14 |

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
| [F40.7 — One commit for each Dependabot update](F40.7-one-commit-per-update.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

The features follow a release from the version number to the runbook:

- **Preparing it.** [F40.1](F40.1-versioning-and-changelogs.md) raises the
  version and turns your notes into its changelog section.
- **Publishing it.** [F40.2](F40.2-publishing-to-pypi.md) uploads the packages
  of a Python library workspace to PyPI.
  [F40.3](F40.3-releasing-a-node-library.md) releases the libraries of a
  `node-lib` repository, as one group by default
  ([ADR-0015](../../../../adr/ADR-0015.md)), and can publish them to npm.
- **Recording it.** [F40.4](F40.4-the-umbrella-release.md) can make one GitHub
  Release for a whole release page marked `shipped`, and
  [F40.5](F40.5-security-evidence.md) can record the result of each security
  control for a release. Both are off until you turn them on.
- **Doing it again.** [F40.6](F40.6-the-releasing-runbook.md) gives the
  repository a runbook for all of it
  ([ADR-0023](../../../../adr/ADR-0023.md)).
  [F40.7](F40.7-one-commit-per-update.md) makes each dependency update one
  commit in it.

[CI](../../../../architecture/ci.md) explains how the release stages work and
how a release is decided. [F35.9](../E35-ci/F35.9-publishing-from-ci.md) covers
the release job itself: when it runs and how a failed release resumes. This epic
records what was promised and why.
