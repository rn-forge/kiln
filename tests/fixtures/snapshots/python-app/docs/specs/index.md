# Specs

This page says where the work on this repository stands and what comes next.
**Start here** when you want to pick something up: the board below says what is
next, the work's own page says what to do, and the decisions it links to say
why.

Work comes in three sizes. An *epic* is one body of work, such as "warn people
about rain". It is made of *features*, and a feature is made of *stories*, each
a piece that one person or agent builds and checks. A *release* is a set of
features that ship together.

## The board

`task docs:generate` builds the two sections below, Releases and Backlog, from
the epic, feature and release pages. Never edit between the markers, because the
next run replaces what is there. To change a status, change it on the item's own
page.

<!-- BEGIN derived board -->

## Releases

| Release | Status | Features |
| -- | -- | -- |

## Backlog

Every feature is on a release or Removed.

<!-- END derived board -->

[The epic list](epics/index.md) has every epic, by number. Ideas that nobody has
agreed to build are in the [ideas list](ideas/index.md).

## Adding the first piece of work

The board is empty until you write an epic. For a made-up weather project, the
first one could be these two files:

```text
docs/specs/epics/E1-E10/E1-rain-warnings/
    index.md                  the epic: why people want a warning
    F1.1-morning-message.md   a feature: a message at seven, and its stories
```

1. Create the folder and `index.md` from the epic template in
   `docs/specs/_structure.md`. Say what the work is for before you list
   anything.
1. Add a page for each feature from the feature template in the same file. Its
   stories go on that page, and each says what must be true when it is done:
   "A subscriber gets the message before 07:05, unless no rain is expected."
1. Run `task docs:generate`. The epic appears in the epic list, and a feature
   without a release appears in the Backlog.
1. Run `task lint`, which tells you if a page is missing something.

## Conventions

These are the rules you need to read the specs. The full ones, with the
templates, are in `docs/specs/_structure.md`.

### Finding and reading the work

- **An ID tells you where an item lives.** Epic `E<n>` holds feature `F<n>.<m>`,
  which holds story `S<n>.<m>.<k>`. So S3.2.1 is in F3.2, in E3. An ID does
  not change once a commit names it or its work starts. A `New` item that no
  commit names takes its new parent's next ID when it moves. Gaps are fine.
- **Every piece of work is in an epic**, finished work included. There is no
  separate build log.
- **Each state is written once, on the item itself:** `New`, `Active`, `Closed`
  or `Removed`. It is in the table on an epic or feature page, and on a
  story's `**State:**` line. A second copy would soon be wrong, so the board
  is built from these.
- **A feature's `Iteration` is its release.** To move a feature to another
  release, change only that row. The release page's scope follows.
- **A feature names what it waits for** in its `Predecessors` row. When it has
  several stories, it also ends with `## Acceptance`, which lists only what a
  person has to check, each line naming its story. What a script can check is
  a test that `task validate` runs.
- **A story is closed when its acceptance holds.** Its `**Acceptance:**` list
  gives results you can observe, and the tests that prove them belong to it.
- **`deferred` marks agreed work that is not ready to start.** Its entry
  criteria say what has to happen first. An idea is different: nobody has
  agreed to it, so it has no ID and no state. It is a row in the
  [ideas list](ideas/index.md), with a page of its own when the row is not
  enough.

### Where things are written down

- **Design stays with the work**, in a feature's `## Design` section or the
  epic's `design.md`. How the repository behaves today is in
  [architecture](../architecture/index.md).
- **A decision is an ADR**, a decision record. Each topic has one, revised in
  place with a dated line under `## Background` when the decision changes.
  [The decision log](../adr/index.md) lists them.
- **An open question stays on the feature or epic it blocks.** Once answered, it
  becomes an ADR or a rejected option on the feature, and the question is
  removed.
