# Release 0 — the canon and the hand-authored goldens

There is nothing in this release for you to install or run. It is the groundwork
for [release 1](../R1-R10/release-1/index.md), the first kiln that generates
repositories.

Before a generator could be written, somebody had to decide what a good
repository looks like. This release did that in two parts. The *canon* is the
written rules: the decision records, the reference standard, the architecture
and the runbook. The *goldens* were example repositories, written by hand to
follow those rules, to compare kiln's later output with. Today a
[golden](../../guides/terms.md) is a repository that kiln generates to test
itself.

kiln's own files were copied by hand from the first golden. In release 1 kiln
[generates them itself](../../specs/epics/E31-E40/E33-generator-core/F33.6-self-hosting.md).

|  |  |
| -- | -- |
| **Status** | shipped |
| **Finish Date** | 2026-09-12 |

## Entry criteria

None — this is the first release.

## Scope

The table that kiln fills in from the feature pages is empty, because this work
was done before kiln's work was split into features and stories. It was two
epics, E1 and E2, which are now part of
[E32](../../specs/epics/E31-E40/E32-render-matrix-and-tests/index.md).

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |

<!-- END derived scope -->

### Done before this release

| Epic | Delivered | Implemented |
| -- | -- | -- |
| E1 | F1.1 The canon; F1.2 Harvest inventory; F1.3 Golden repos; F1.4 Generated-body assertion; F1.5 Owner review loop | 2026-09-09 |
| E2 | F2.8 Rename the goldens and add the missing ones; F2.10 Prove declarative CLI construction | 2026-09-12 |

The other numbers in E2 are not missing work. F2.1–F2.7 belong to pykit, the
project that publishes the Python libraries kiln is built on. F2.9, which moved
kiln from a branch of those libraries to their released versions, was put off to
a later release and became part of
[E7](../../specs/epics/E1-E10/E7-pykit-release-pin-flip/index.md).

## Decisions

- [ADR-0001–ADR-0007](../../adr/index.md) — the decision log this release wrote.
  The records were renumbered on 2026-09-15 (`9d96478`), so
  [release 1](../R1-R10/release-1/index.md#decisions) lists them too.

## Breaking changes

None.

## Progress

Shipped. Nothing remains.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](1|2)\.[0-9]'
```

None: this release's commits predate subjects that name IDs.

## Exit criteria

- E1's acceptance block, the commands that check the epic, passes — **met**
  2026-09-09.
- E2's acceptance block passes — **met** 2026-09-12.
- The owner has read every golden file as if it were the finished repo (F1.5).

## Shipped

- E1 shipped 2026-09-09 at `fe7bc70`, reviewed at `e1c4abb`.
- E2 shipped 2026-09-12 at `afcfa07`.
- No tag was cut: this release carried no generator code to version.
