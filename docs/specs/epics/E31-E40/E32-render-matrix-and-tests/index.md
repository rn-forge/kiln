# E32 — The render matrix, the snapshots and the tests

A mistake in one of kiln's templates reaches every repository that uses it.
Reading the template does not always show the mistake, because what comes out
also depends on the *archetype* (the kind of repository) and on the options it
was created with. The documents that describe kiln's standard can go wrong too,
by falling behind the code.

This epic is how kiln checks its own output, so that most mistakes show up
before a repository meets them. kiln *renders* repositories (generates their
files from the templates) and runs their own checks. It keeps a committed copy
of what the templates produce, compares its documents with its code, and holds
its own tests to a few rules. The epic also covers what a freshly rendered
repository starts with.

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

The features, in order:

- [F32.1](F32.1-the-canon.md) keeps the written standard short and in step with
  the code.
- [F32.2](F32.2-the-render-matrix.md) renders whole repositories and runs their
  checks. Its
  [review policy](F32.2-the-render-matrix.md#template-review-policy) says how
  a template change is approved.
- [F32.3](F32.3-render-snapshots.md) commits the rendered files, so you review a
  template change as a diff of real output.
- [F32.4](F32.4-a-suite-that-follows-the-code.md) keeps kiln's tests about
  behaviour, and gives them the same result on any machine.
- [F32.5](F32.5-what-a-new-repository-starts-with.md) says what a new repository
  holds on its first day, including a command line that is declared and built
  by the rn-forge libraries, not by copied code
  ([ADR-0002](../../../../adr/ADR-0002.md)).

[The generator page](../../../../architecture/generator.md#how-renders-are-proven)
describes how these proofs work together today.

## Considered and rejected

- **An application framework inside kiln.** It would tie a running application
  to the generator that made its repository.
