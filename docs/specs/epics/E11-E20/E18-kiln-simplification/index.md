# E18 — kiln simplification

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-11-14 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F18.1 — Tests named by behaviour](F18.1-tests-named-by-behaviour.md) | Closed | release-1 | 4 Closed |
| [F18.2 — Spec IDs out of the code and the docs outside the specs](F18.2-ids-out-of-code-and-docs.md) | Closed | release-1 | 4 Closed |
| [F18.3 — One epic per area](F18.3-area-epics.md) | Closed | release-1 | 14 Closed |
| [F18.4 — `feature/v1` lands on `main` as one commit](F18.4-one-commit-on-main.md) | New | deferred | 2 New |
| [F18.5 — Tests that survive a refactor](F18.5-tests-survive-a-refactor.md) | Closed | release-1 | 4 Closed |
| [F18.6 — `commands` is a package, one module per command](F18.6-commands-package.md) | Closed | release-1 | 3 Closed |
| [F18.7 — One owner per concept](F18.7-one-owner-per-concept.md) | Closed | release-1 | 4 Closed |
| [F18.8 — Modules meet only through composition](F18.8-modules-meet-through-composition.md) | Closed | release-1 | 3 Closed |
| [F18.9 — Large files split by job](F18.9-large-files-split.md) | Closed | release-1 | 4 Closed |
| [F18.10 — The defects the reviews confirmed](F18.10-review-defects.md) | Closed | release-1 | 11 Closed · 4 Removed |
| [F18.11 — Checks police the repository, not kiln's output](F18.11-checks-police-repository-content.md) | Closed | release-1 | 2 Closed |
| [F18.12 — The review defects release 1 takes](F18.12-release-1-review-defects.md) | Closed | release-1 | 3 Closed |
| [F18.13 — Build briefs outside the record](F18.13-build-briefs-outside-the-record.md) | Closed | release-1 | 4 Closed |
| [F18.14 — A kiln pin is a commit](F18.14-a-pin-is-a-commit.md) | Closed | release-1 | 4 Closed |
| [F18.15 — Docs a new reader can follow](F18.15-docs-a-new-reader-can-follow.md) | Active | release-1 | 2 New · 2 Closed |
| [F18.16 — A failed command leaves the repository usable](F18.16-a-failed-command-leaves-the-repository-usable.md) | Active | release-1 | 2 New · 2 Closed |
| [F18.17 — CI runs the checks it implies](F18.17-ci-runs-the-checks-it-implies.md) | Active | release-1 | 2 New · 2 Closed |
| [F18.18 — The board renderer is split](F18.18-the-board-renderer-is-split.md) | Active | release-1 | 1 Closed |

<!-- END derived features -->

Simplifies kiln's code, tests and specs before v1, then lands `feature/v1` on
`main` as a single commit. It acts on the kiln-simplification idea (retired
2026-12-23). The epic was renamed from "The v1 spec rewrite and one commit on
main" on 2026-11-10, when the code review of that date added F18.5 to F18.11.

### The order

```text
F18.5 tests survive a refactor ─→ F18.6 commands package ─→ F18.7 one owner per concept
  ─→ F18.8 composition only ─→ F18.9 large files split
  ─→ F18.12 release-1 review defects ─→ F18.13 briefs outside the record
  ─→ F18.14 a pin is a commit
  ─→ F18.1 test renames ─→ F18.2 IDs out ─→ F18.3 area epics
  ─→ F18.15 docs · F18.16 failed commands · F18.17 CI · F18.18 board renderer
  ─→ F18.4 one commit on main
release 2: F18.10 review defects · F18.11 checks police the repository
```

F18.5 to F18.9 change no behaviour. They come before the spec rewrite, so that
F18.3's area epics describe the simplified code, and before F18.1, so that the
renames land in test files already organised by subject. F18.10 and F18.11
change what kiln renders or reports, so they wait for the tag. The owner
confirmed that split on 2026-11-13, and moved three of F18.10's defects to
release 1 as F18.12, built after F18.9. On 2026-11-14 the owner added F18.13,
which comes before the spec rewrite, so that F18.3 cuts the briefs to a rule
that keeps them out, and F18.14, so that repositories following kiln's branch
pin a commit until the tag.

On 2026-12-27 the reviews that led to E30 were run again, with six more skills.
14 of their 18 earlier findings were fixed. The owner added what the second run
found as F18.15 to F18.18, before F18.4. F18.15 and F18.16 come first, because
they affect a new user and a repository's files; F18.17 and F18.18 follow. The
four share no source files, so they can be built in parallel.

### The spec rewrite (F18.1 to F18.4)

Rewrites the specs to describe kiln as it is at v1, one epic per area of the
product, and lands `feature/v1` on `main` as a single commit. The spec format
stays: metadata tables, headings, derived regions and the ID taxonomy. Only the
prose inside them is cut. Build lists, verbatim code and step-by-step briefs
were needed while smaller models built the stories. Now that the code exists,
they are redundant and only drift.

The rewrite was planned as the last work in release 1, before the tag
([F38.4](../../E31-E40/E38-commands-and-upgrade/F38.4-the-kiln-pin.md)), and it
starts once every other release-1 story has closed. Starting earlier would mean
merging the rewrite against every story still closing in the shared checkout.

Source: the owner's decisions of 2026-11-06, refined from the
kiln-simplification idea.

## Context

### Owner decisions (2026-11-06)

- **The spec format stays.** Only the prose inside it is cut.
- **One epic per area of the product.** Each area epic describes the current
  state, in place of the epics that record how kiln got there.
- **Explanations live in the specs.** Release pages summarise scope and status
  only.
- **`docs/plans/` is removed.** It is historical context only.
- **Test names lose their story IDs.** Each test is named after the behaviour it
  proves.
- **`feature/v1` is kept for reference.** `main` takes one squashed commit.

### What the rewrite has to handle (measured 2026-11-06)

| Measure | Value |
| -- | -- |
| Specs | 240,884 words in 89 files. The largest feature is F6.1, at 15.0k words. |
| `plans/` and `releases/` | 44,843 words |
| `feature/v1` ahead of `main` | 312 commits. `main` holds only `initial commit`. |
| Test functions named `test_s<id>_…` | 1,366 |
| Spec-ID references outside `specs/` | `releases/R1-R10/release-1` 296, `plans/context.md` 34, the ADRs about 70, `README.md` 7, `runbooks/cutover.md` 6, `src/` 15 |
| Pages linking into `plans/` | 27, plus `mkdocs.yml` and `docs/_areas.yml` |

Re-measured 2026-12-23, by the architecture review whose work is now in the area
epics, such as [E33](../../E31-E40/E33-generator-core/index.md): the specs had
grown to 385,869 words, 159k of them in closed epics, and E19 to E29 had opened
since. F18.3 covers them too, and S18.3.11 keeps the reset from growing back.

### Numbering

The area epics take the next free IDs. The old IDs are not reused, because
`feature/v1`'s commits name them and that branch is kept. Each area epic carries
one plain line under its table, `Replaces: E4, E15`, which leads from an area
back to the old IDs and from there to the branch. There is no separate mapping
table. E18 stays on `main` as the record of the reset.

### Other repositories

pykit's and ngkit's specs cite kiln spec IDs, so the rewrite leaves those
citations dangling. Those pages are theirs to fix: each restates the requirement
in its own words before its cutover adopts from the release-1 tag. Nothing in
this epic edits another repository.

## Open questions

- An area epic is `Closed` once v1 ships. When new work arrives later, does it
  go into that epic as a `New` feature, which reopens the epic to `Active`, or
  into a new epic? It does not block E18, but it should be settled before the
  first post-v1 feature.
