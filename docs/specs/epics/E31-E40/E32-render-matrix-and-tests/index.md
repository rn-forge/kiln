# E32 — The render matrix, the snapshots and the tests

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-09 |
| **Closed Date** | 2026-12-15 |

Replaces: F1.1, F1.2, F1.3, F1.4, F1.5, F2.8, F2.10, F3.1, F3.4, F4.4, F28.1,
F28.10

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F32.1 — The canon](F32.1-the-canon.md) | Closed | release-1 | 2 Closed |
| [F32.2 — The render matrix](F32.2-the-render-matrix.md) | Closed | release-1 | 3 Closed |
| [F32.3 — Committed render snapshots](F32.3-render-snapshots.md) | Closed | release-1 | 2 Closed |
| [F32.4 — A suite that follows the code](F32.4-a-suite-that-follows-the-code.md) | Closed | release-1 | 3 Closed |
| [F32.5 — What a new repository starts with](F32.5-what-a-new-repository-starts-with.md) | Closed | release-1 | 5 Closed |

<!-- END derived features -->

kiln states the repository standard in written documents and renders it from
templates. This epic covers how that output is proven: the documents held to the
code, the render matrix, the committed snapshots, the shape of the test suite,
and what a freshly rendered repository starts with.

The
[generator page](../../../../architecture/generator.md#how-renders-are-proven)
says how the proofs fit together. kiln builds on the rn-forge libraries instead
of copying their mechanisms ([ADR-0002](../../../../adr/ADR-0002.md)), which is
why a new program declares its command line rather than carrying code that
builds it.

## Considered and rejected

- An application framework inside kiln: it would couple a running application to
  the generator that made its repository.
