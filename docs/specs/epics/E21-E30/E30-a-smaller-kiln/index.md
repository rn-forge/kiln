# E30 — A smaller kiln

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-12-23 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F30.1 — kiln ships numbered releases](F30.1-kiln-ships-releases.md) | Closed | release-1 | 3 Closed |
| [F30.2 — Layout rules leave the decision log](F30.2-layout-rules-leave-the-decision-log.md) | Active | release-1 | 1 New · 1 Closed |
| [F30.3 — Override keys earn their place](F30.3-override-keys-earn-their-place.md) | Active | release-1 | 1 New · 2 Closed · 1 Removed |
| [F30.4 — The CI planner's boundary](F30.4-the-ci-planner-boundary.md) | Closed | release-1 | 1 Closed |
| [F30.5 — The work-item model's boundary](F30.5-the-work-item-model-boundary.md) | Active | release-1 | 1 New · 1 Closed |
| [F30.6 — Release coupling with pykit and ngkit](F30.6-coupling-with-pykit-and-ngkit.md) | Active | release-1 | 3 New · 1 Closed |
| [F30.7 — Every archetype has an adopter](F30.7-archetypes-have-adopters.md) | Active | release-1 | 1 New · 1 Closed |
| [F30.8 — The composer is a layer the import contracts check](F30.8-the-composer-is-a-layer.md) | Active | release-1 | 1 New · 1 Closed |
| [F30.9 — One undo for an apply](F30.9-one-undo-for-an-apply.md) | Closed | release-1 | 6 Closed |
| [F30.10 — Migrations retire by measurement](F30.10-migrations-retire-by-measurement.md) | Closed | release-1 | 2 Closed |
| [F30.11 — The working branch is checked](F30.11-the-working-branch-is-checked.md) | Active | release-1 | 1 Active · 2 Closed |
| [F30.12 — One helper per job](F30.12-one-helper-per-job.md) | Closed | release-1 | 3 Closed |
| [F30.13 — `kiln-devops` fails one way](F30.13-kiln-devops-fails-one-way.md) | Closed | release-1 | 1 Closed |
| [F30.14 — Coverage counts branches](F30.14-coverage-counts-branches.md) | Active | release-1 | 1 New · 1 Closed |

<!-- END derived features -->

Cuts kiln's scope to what its adopters use, loosens the release coupling between
kiln, pykit and ngkit (F30.1–F30.7), and pays down the code debt the same
reviews found (F30.8–F30.14). The first half is mostly the owner's decisions;
most of the second can be built now. It comes from the architecture review of
2026-12-23, which re-measured and extended three findings of the 2026-10-20
review: the work-item model, archetypes without adopters, and coupling with
pykit. The spec rewrite is not here: it is
[F18.3](../../E11-E20/E18-kiln-simplification/F18.3-area-epics.md). Its scope
was settled on 2026-12-23: E30 is built before release 1.

## Context

### What the review kept

The core model is sound and stays as it is: complete-or-absent ownership
([ADR-0003](../../../../adr/ADR-0003.md)), rendering only from committed
configuration ([ADR-0004](../../../../adr/ADR-0004.md)), CI running the pinned
kiln read-only ([ADR-0006](../../../../adr/ADR-0006.md)), templates reviewed as
rendered snapshots, and one distribution of modules under import contracts
([ADR-0001](../../../../adr/ADR-0001.md)).

### What the review found (measured 2026-12-23)

| Measure | Value |
| -- | -- |
| Product code under `src/` | ~18.5k lines: `modules/` 11.4k, `devops/` 3.6k, `commands/` 1.6k, `migrations/` 1.0k |
| Tests | ~45k lines; snapshots 390 files in 7 cells |
| Specs | 385,869 words, 159k of them in closed epics |
| ADRs | 27 records, 18.8k words |
| Adopting repositories | 17, pinned to 13 different kiln commits; none on a tag |
| Override keys | 10 of 17 repositories set none; `tasks.command_overrides` is set by none |
| Archetypes with no adopter | `python-web-api` |
| `devops/` commits | 43, of which 25 also touch `modules/` |
| Upstream-pin rows on the board | 16, each a kiln feature that waited on a pykit or ngkit release |

kiln is three products in one distribution: the generator and standard, the CI
planner (`devops/`), and the work-item model (`modules/docs/work/`, 917 lines).
Each changes at its own rate, and every change to any of them reaches every
adopter as a kiln pin bump.

### Order

Confirmed 2026-12-23, after the three reviews below. Stories in one step that
share a file are built one at a time.

1. **Now, while pull request #3 is open:** S30.11.3 (CI green again: its first
   run in 526 commits failed), then S30.11.2 (the lock catches up), and
   S30.9.1 (a failed upgrade leaves other writers' files alone). The first two
   put the branch back under CI, and the third is the only finding that can
   lose work.
1. **Build stories that wait on no decision:** S30.13.1, then S30.12.2 (both
   edit `devops/`); S30.12.1; S30.12.3; S30.9.3; S30.9.4; S30.2.1; and S30.3.1
   once the owner confirms it.
1. **Decisions, compared in parallel and taken by the owner** (all but S30.6.2
   are taken)**:** S30.1.1 together with F30.10's `kiln_ref` key, then
   S30.11.1, S30.7.1, S30.3.2, S30.5.1, S30.14.1, S30.8.1, S30.9.2 and
   S30.6.2.
1. **Builds those decisions unlock:** S30.1.2 and S30.1.3; F30.10, then S30.9.5
   and S30.9.6, then S30.8.2, in that order, because they all rewrite
   `migrations/__init__.py` or `modules/core/cycle.py` and the composer's move
   is easiest to check when nothing else is in flight; S30.3.3, S30.3.4,
   S30.5.2 and S30.7.2, one at a time where they share a file; S30.14.2.
1. **After F30.1:** S30.6.3 and S30.6.4, which assume an adopter pins a release
   rather than a commit. Their decision, S30.6.1, and S30.4.1 are closed.
1. **Last:** S30.2.2, after
   [S18.3.1](../../E11-E20/E18-kiln-simplification/F18.3-area-epics.md#s1831-where-current-behaviour-lives)
   says where the text cut from a record goes.

### The system-design review (2026-12-23)

A second review the same day, of the code rather than the scope, added three
features. The first is [F30.8](F30.8-the-composer-is-a-layer.md): the composer
lives in `modules/core`, about ten function-level imports break the cycles that
causes, and the layers contract names none of kiln's real packages. The second
is [F30.9](F30.9-one-undo-for-an-apply.md): four recovery mechanisms guard one
apply, and a failed upgrade can revert other writers' files under `docs/`. The
third is [F30.10](F30.10-migrations-retire-by-measurement.md): migrations run on
every apply and retire on a condition nothing can observe. It also added a
constraint to S30.1.1 and a data point to F30.4. All three are independent of
F30.1, but S30.1.1's header question and F30.10's `kiln_ref` key should be
decided together.

### The tech-debt review (2026-12-23)

A third review the same day looked at code, test, dependency and CI debt, and
added four features. The most urgent is
[F30.11](F30.11-the-working-branch-is-checked.md): nothing checked `feature/v1`
for 526 commits, because CI, Sonar and Dependabot all point at `main`. The draft
pull request #3 was reopened the same day as a stopgap.
[F30.12](F30.12-one-helper-per-job.md) removes duplicated helpers and bypassed
constants. [F30.13](F30.13-kiln-devops-fails-one-way.md) makes `kiln-devops`
fail one way, and [F30.14](F30.14-coverage-counts-branches.md) measures branch
coverage. The review also added a note each to F30.5 and F30.9. Line coverage
was 97.8%, and suppressions and dead code were negligible.

### Decisions of 2026-12-23

E30 is built before release 1, so a removal needs no migration in the adopters.
The owner took S30.1.1 (D), S30.3.2, S30.4.1 (A), S30.5.1, S30.6.1 (B), S30.7.1,
S30.8.1 (B), S30.9.2 (B) and S30.11.1, and kept the key S30.3.1 would have
removed. Each choice is recorded on its story, and each of those stories now
only writes its ADR or standard section and the build stories it adds. The
assumptions of S30.9.3, S30.10.1, S30.13.1 and F30.2 are confirmed. S30.6.2 and
S30.14.1 still measure before the owner decides.

### Decisions of 2026-12-25

The owner confirmed the assumptions of S30.3.4, S30.5.2, S30.6.3, S30.6.4 and
S30.7.2, took S30.14.1 (branches are measured in every Python archetype, through
the template) and moved `config` below the concern modules in
[ADR-0030](../../../../adr/ADR-0030.md). S30.6.2 stays open: the owner wants to
discuss whether another consumer will need those APIs. What is left:

| Story | Waits on |
| -- | -- |
| S30.8.2 | Nothing; needs a brief |
| S30.3.4, S30.5.2, S30.7.2, S30.14.2 | Nothing; each needs a brief |
| S30.6.3, S30.6.4 | Nothing, F30.1 being closed; each needs a brief |
| S30.6.2 | The owner, on its open question |
| S30.11.2 | Nothing: pull request #3 is green at `938b08c0`; its acceptance is to be checked |
| S30.2.2 | S18.3.1 |
