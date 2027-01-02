# E7 — pykit releases, and the pin flip

A repository made with kiln follows a branch of kiln, and looks there when you
ask it to move to a newer version. Today that branch is `feature/v1`, where
release 1 is being built. Once release 1 is on `main`, `feature/v1` stops
moving, and a repository that still follows it would find nothing new there. The
work left in this epic would move every repository on kiln, and every one that
`kiln new` creates, to `main`.

The *pin flip* in the title was an earlier step: kiln's default source for the
rn-forge libraries, which live in pykit, changed from a branch to a release.
That and the rest of the epic have shipped and are part of
[E38](../../E31-E40/E38-commands-and-upgrade/index.md) and
[E39](../../E31-E40/E39-dependencies-and-baseline/index.md).

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-10-14 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F7.9 — Repositories follow kiln's `main` after release 1](F7.9-repos-follow-main.md) | New | release-2 | 2 New |

<!-- END derived features -->

[F7.9](F7.9-repos-follow-main.md) is the one open feature. It is the first work
of [release 2](../../../../releases/R1-R10/release-2/index.md), and starts once
release 1 is on `main`.
