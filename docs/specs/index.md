# Specs

This page says where the work on kiln stands and what comes next. After that
come the rules for adding to the work.

Work here comes in three sizes. An *epic* is one body of work, such as kiln's
CI. It is made of *features*, and a feature is made of *stories*, each a piece
that one person or agent builds and checks. A *release* is the set of features
that ship together. To see what kiln is made of, use
[the epic list](epics/index.md).

## Where kiln stands

Release 1 is the first version of kiln, and most of it is built: kiln generates
its Python, web, Node and docs-only repositories, checks them, and generates its
own files too. The code is on the branch `feature/v1`. There is no release tag
yet. The release ships when the owner, who decides what goes into kiln, lands
that branch on `main`, and it is then tagged `v0.1.0`.

This work is still open, and comes before that. Together it covers every feature
the table below counts as Active or New in release 1:

- **Every repository on kiln, brought up to date**
  ([F38.10](epics/E31-E40/E38-commands-and-upgrade/F38.10-retiring-the-migrations.md)).
  kiln still carries code that converts repositories made by older versions.
  Once every repository has been upgraded, that code is deleted.
- **Ports you can choose for the dev servers**
  ([F34.7](epics/E31-E40/E34-tasks-and-formatting/F34.7-dev-server-ports.md)).
  This is built. It waits for the owner to run two web apps side by side.
- **CI that runs every check it claims**
  ([F35.10](epics/E31-E40/E35-ci/F35.10-ci-runs-every-check-it-claims.md)).
  This is built. It waits for the owner to look at one CI run each of a Node
  library and a web app, after the branch is pushed.
- **Error messages that keep their text**
  ([F38.11](epics/E31-E40/E38-commands-and-upgrade/F38.11-messages-you-can-act-on.md)).
  Its other fixes are built. An error still loses whatever stands in square
  brackets, and the fix belongs in the `rn-forge-cli` library, so it waits for
  a release of that.
- **A gate you can run for every story**
  ([F34.10](epics/E31-E40/E34-tasks-and-formatting/F34.10-a-gate-for-every-story.md)).
  Every story is built. The slowest tests are cheaper, and every repository
  with code has a quick form of `task validate`. What is left is for the owner
  to check.
- **A job of your own that waits for kiln's checks**
  ([F35.12](epics/E31-E40/E35-ci/F35.12-a-declared-job-waits-for-other-checks.md)).
  A repository that releases from its own job can publish while the secret
  scan is still running. It is ready for a brief.
- **One Python version, chosen by the repository**
  ([F35.13](epics/E31-E40/E35-ci/F35.13-one-python-version.md)). CI overrides
  the version in `.python-version`, so the two can differ and CI then fails.
  It is ready for a brief.
- **`feature/v1` on `main`, as one commit**
  ([F18.4](epics/E11-E20/E18-kiln-simplification/F18.4-one-commit-on-main.md)).
  This is the last step. The board lists it as deferred and not under
  release 1, because it starts only when the owner picks it up.

### What comes next

Release 2 starts after release 1, with two pieces of work:

- **Repositories follow kiln's `main`** instead of `feature/v1`
  ([F7.9](epics/E1-E10/E7-pykit-release-pin-flip/F7.9-repos-follow-main.md)).
  This comes first, because `feature/v1` stops moving when release 1 ships.
- **Azure DevOps as a second CI provider**
  ([E8](epics/E1-E10/E8-ado-provider/index.md)), for teams whose code is in
  Azure DevOps. It also waits for answers to the open questions on its pages.

The rest is agreed but not scheduled. Each item waits for something to happen:

| Work | What it waits for |
| -- | -- |
| [E10](epics/E1-E10/E10-kiln-generators/index.md), commands that generate framework code, such as a new Django app | Release 1 has shipped, and the owner picks it up |
| [F5.4](epics/E1-E10/E5-web-archetypes/F5.4-django-scaffold.md), starter code for a Django API | A real repository needs Django |
| [F21.3](epics/E21-E30/E21-release-security-evidence/F21.3-scorecard-on-the-release-commit.md), a security score for the exact commit a release was made from | Someone who uses a release needs that score |

Ideas that nobody has agreed to build are in the [ideas list](ideas/index.md).

## The board

`task docs:generate` builds the two sections below, Releases and Backlog, from
the epic, feature and release pages. Never edit between the markers, because the
next run replaces what is there. To change a status, change it on the item's own
page.

<!-- BEGIN derived board -->

## Releases

| Release | Status | Features |
| -- | -- | -- |
| [Release 2 — Azure DevOps as a second CI provider](../releases/R1-R10/release-2/index.md) | planned | 6 New |
| [Release 1 — kiln generates and self-hosts the Python and web archetypes](../releases/R1-R10/release-1/index.md) | in progress | 5 Active · 2 New · 103 Closed |
| [Release 0 — the canon and the hand-authored goldens](../releases/release-0/index.md) | shipped (2026-09-12) | — |

## Backlog

Features with no Iteration, by State and epic.

### Deferred

| Epic | Features | Entry criteria |
| -- | -- | -- |
| [E5 — The web archetypes](epics/E1-E10/E5-web-archetypes/index.md) | [F5.4](epics/E1-E10/E5-web-archetypes/F5.4-django-scaffold.md) | Per feature; see the epic. |
| [E10 — kiln generators](epics/E1-E10/E10-kiln-generators/index.md) | — | release-1 has shipped and the owner picks this up for elaboration |
| [E18 — kiln simplification](epics/E11-E20/E18-kiln-simplification/index.md) | [F18.4](epics/E11-E20/E18-kiln-simplification/F18.4-one-commit-on-main.md) | Per feature; see the epic. |
| [E21 — Release security evidence, generated by CI](epics/E21-E30/E21-release-security-evidence/index.md) | [F21.3](epics/E21-E30/E21-release-security-evidence/F21.3-scorecard-on-the-release-commit.md) | Per feature; see the epic. |

<!-- END derived board -->

## Building a story

A story that is ready to build has a *brief*, a temporary file with the build
instructions, in its epic's `_briefs/` folder.

1. Read `README.md`, the [conventions](#conventions) below, the feature's page
   and the story's brief.
1. Write the tests first, and name each `test_<subject>_<behaviour>` after the
   behaviour it proves. Put no spec ID in its name, docstring or comments.
   Every acceptance item that a script can check is a test, so no other script
   has to check the story.
1. Build what the brief says, and nothing it does not list.
1. Run `task validate:quick`, and every test the brief names, slow ones
   included.
1. Record in the brief's result what the build settled.
1. Commit nothing before the review.

After a rebase that brings in other work, run `task validate:quick` again. The
full gate, `task validate`, takes longer, so it does not run for each story. It
runs once for a *group*, the stories that are built side by side and merged
before the next ones start. Whoever merges the last of them runs it on the
branch they were merged into. It also runs before every push.

## Conventions

The full rules for a spec page, with templates, are in
`docs/specs/_structure.md`. kiln writes that file into every repository that
tracks its work this way. These are the ones you need to read the specs, and the
few that are kiln's own.

### Finding and reading the work

- **An ID tells you where an item lives.** Epic `E<n>` holds feature `F<n>.<m>`,
  which holds story `S<n>.<m>.<k>`. So S34.7.1 is in F34.7, in E34. An ID does
  not change once a commit names it or its work starts.
- **Every piece of work is in an epic**, finished work included. There is no
  separate build log.
- **Each state is written once, on the item itself:** `New`, `Active`, `Closed`
  or `Removed`. It is in the table on an epic or feature page, and on a
  story's `**State:**` line. A second copy would soon be wrong, so the board
  is built from these.
- **A feature's `Iteration` is its release.** To move a feature to another
  release, change only that row. The release page's scope follows.
- **A story is closed when its acceptance holds.** Its `**Acceptance:**` list
  gives results you can observe, and the tests that prove them belong to it.
- **`deferred` marks agreed work that is not scheduled.** Its entry criteria say
  what has to happen first. An idea is different: nobody has agreed to it, so
  it has no ID and no state.

### Where things are written down

- **Design stays with the work**, in a feature's `## Design` section or the
  epic's `design.md`. How kiln behaves today is in
  [architecture](../architecture/index.md).
- **A decision is an ADR**, a decision record. Each topic has one, revised in
  place when the decision changes. [The decision log](../adr/index.md) lists
  them.
- **An open question stays on the feature or epic it blocks.** Once answered, it
  becomes an ADR or a rejected option on the feature, and the question is
  removed.
- **To learn why something is the way it is**, read the decision log, then git
  history. kiln's early planning record was in `docs/plans/` until 2026-11-17
  and is now only in git.

### kiln's own rules

- **A feature's `## Acceptance` section holds no script.** `task validate`
  already runs every check that a script can make, because each is a story's
  test. The section holds only what the owner has to judge, such as whether a
  page reads well. Every feature with several stories has this section.
  Features that were already closed keep the text they had.
- **A comment in a command block goes on its own line**, above the command. If
  you line comments up in a column beside the commands, `task format` can
  leave them misaligned.
