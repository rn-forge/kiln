# E18 — kiln simplification

kiln creates repositories and checks that they keep to one standard. Both its
code and its record of the work had become hard to follow. A review on
2026-10-20 asked whether kiln was over-complicated. It answered yes, though
mostly in its process and in the standard it enforced, and less in the generator
code. Two reviews of the code, on 2026-11-05 and 2026-11-10, found the same rule
written in several places, and copies that no longer agreed. On this epic's
pages, "the reviews" means these three and the code and architecture reviews
that followed in December.

This epic is the record of how kiln was cut down to its current shape before
version 1. It simplified the code and the tests, fixed the defects the reviews
had confirmed, and replaced the specs with one epic for each area of the
product. All of that is finished. One step is still to come:
[F18.4](F18.4-one-commit-on-main.md) lands `feature/v1`, the branch the work was
done on, on `main` as a single commit.

For how kiln works today, read the
[architecture pages](../../../../architecture/index.md) and the area epics, E31
to E40, on the [epics page](../../index.md).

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
| [F18.15 — Docs a new reader can follow](F18.15-docs-a-new-reader-can-follow.md) | Closed | release-1 | 4 Closed |
| [F18.16 — A failed command leaves the repository usable](F18.16-a-failed-command-leaves-the-repository-usable.md) | Closed | release-1 | 4 Closed |
| [F18.17 — CI runs the checks it implies](F18.17-ci-runs-the-checks-it-implies.md) | Closed | release-1 | 5 Closed |
| [F18.18 — The board renderer is split](F18.18-the-board-renderer-is-split.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

## What was wrong

The findings of the 2026-10-20 review were kept on a page called "kiln
simplification" in the specs' ideas folder, which holds work nobody has agreed
to yet. Other pages of this epic call it the kiln-simplification idea. The
review of 2026-11-05 added numbered defects to it. The review of 2026-11-10
checked all of that again and turned it into
[F18.5](F18.5-tests-survive-a-refactor.md) to
[F18.11](F18.11-checks-police-repository-content.md). The page was retired on
2026-12-23 and is in git history.

Three problems stood out:

- **The code was hard to change safely.** One file held every command, the same
  fact was worked out in several places, and the tests were tied to where the
  code sat.
- **The reviews found real defects.** `kiln doctor`, the command that checks a
  repository, never ran one of its own checks, for example.
- **The specs had become a burden.** Smaller AI models had built the stories,
  and they needed build lists, verbatim code and step-by-step instructions,
  called *briefs*. Once the code existed, all of that was redundant, and it
  could only *drift*, that is, stop matching the code.

The epic began as "The v1 spec rewrite and one commit on main". It took its
present name on 2026-11-10, when that day's review added the work on the code.

## What changed, and in what order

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

The diagram is the plan, with later additions put in their place. The work
mostly followed it, with two differences. F18.13 closed first, on 2026-11-14,
the same day as F18.5. And F18.10 and F18.11, which the diagram puts in release
2, were built earlier and are counted in release 1. This is the order in which
the features closed:

- **2026-11-14:** F18.13, then F18.5.
- **2026-11-17:** F18.6, F18.7, F18.8, F18.9, F18.12, F18.14, F18.1, then F18.2.
- **2026-11-24:** F18.10 and F18.11.
- **2026-12-27:** F18.3, then F18.15, F18.16 and F18.18.
- **2026-12-28:** F18.17.

The features fall into four groups.

**The code, without changing what it does (F18.5 to F18.9).** These came before
the spec rewrite, so that the area epics would describe the simplified code.
They also came before F18.1, so that its renames would land in test files
already organised by subject.

**The defects (F18.10 to F18.12).** F18.10 and F18.11 change what kiln *renders*
(generates from its templates) or reports, so they were to wait until after the
release 1 tag. The owner confirmed that split on 2026-11-13 and moved three of
F18.10's defects to release 1 as [F18.12](F18.12-release-1-review-defects.md),
built after F18.9. In the end F18.10 and F18.11 did not wait. They closed on
2026-11-24, before release 1 had shipped, and on 2026-12-10 every feature then
planned for release 2 was moved to release 1. The diagram still shows the
earlier plan.

**Two additions of 2026-11-14 (F18.13 and F18.14).** The owner added both.
[F18.13](F18.13-build-briefs-outside-the-record.md) made a rule that keeps
briefs out of the specs. It came before the spec rewrite, so that F18.3 would
cut the old briefs to a rule that stops new ones from collecting.
[F18.14](F18.14-a-pin-is-a-commit.md) was for repositories that followed kiln's
branch. It had them *pin*, or name, one exact commit of kiln until there was a
tag.

**The second round (F18.15 to F18.18).** Three reviews on 2026-12-23, of kiln's
architecture, its system design and its technical debt, had led to an epic
called E30, "A smaller kiln", which the area epics have since absorbed. On
2026-12-27 those reviews were run again, with six more review skills. Of the 18
findings they had made the first time, 14 were fixed. The owner added what the
second run found as F18.15 to F18.18, to be done before F18.4.
[F18.15](F18.15-docs-a-new-reader-can-follow.md) and
[F18.16](F18.16-a-failed-command-leaves-the-repository-usable.md) came first,
because they affect a new user and a repository's files.
[F18.17](F18.17-ci-runs-the-checks-it-implies.md) and
[F18.18](F18.18-the-board-renderer-is-split.md) followed. The four shared no
source files, so they could be built in parallel. The last of them closed on
2026-12-28.

## The spec rewrite (F18.1 to F18.4)

The specs recorded how kiln had been built, epic by epic, and not what it had
become. The spec rewrite replaced them with epics that describe kiln as it is at
version 1.

It was planned as the last work in release 1, before the tag
([F38.4](../../E31-E40/E38-commands-and-upgrade/F38.4-the-kiln-pin.md)), and was
to start once every other story of the release had closed. Several sessions
worked in the same checkout, so starting earlier would have meant merging the
rewrite with every story still closing there. F18.1 and F18.2 closed on
2026-11-17. The owner parked F18.3 and F18.4 on 2026-11-21, then took up F18.3
on 2026-12-26, and it closed the next day.

### What the owner decided (2026-11-06)

These decisions refined what the ideas page had proposed.

- **The spec format stays.** That means the metadata tables, the headings, the
  *derived regions* (the tables kiln builds from other pages) and the scheme
  of IDs. Only the prose inside them is cut.
- **One epic per area of the product.** Each area epic describes the current
  state, in place of the epics that recorded how kiln got there.
- **Explanations live in the specs.** Release pages summarise scope and status
  only.
- **`docs/plans/` is removed.** It was historical context only.
- **Test names lose their story IDs.** Each test is named after the behaviour it
  proves.
- **`feature/v1` is kept for reference.** `main` takes one squashed commit.

[F18.3](F18.3-area-epics.md) later made the second and third decisions more
exact. On 2026-12-26 the owner chose that an area epic holds the shipped work
and the reasoning behind it, while a description of how kiln behaves today goes
to the [architecture pages](../../../../architecture/index.md), which the epic
links to.

### How much there was to rewrite

This is what the rewrite had to handle, measured on 2026-11-06:

| Measure | Value |
| -- | -- |
| Specs | 240,884 words in 89 files. The largest feature was F6.1, at 15.0k words. |
| `plans/` and `releases/` | 44,843 words |
| `feature/v1` ahead of `main` | 312 commits. `main` held only `initial commit`. |
| Test functions named `test_s<id>_…` | 1,366 |
| Spec-ID references outside `specs/` | `releases/R1-R10/release-1` 296, `plans/context.md` 34, the ADRs about 70, `README.md` 7, `runbooks/cutover.md` 6, `src/` 15 |
| Pages linking into `plans/` | 27, plus `mkdocs.yml` and `docs/_areas.yml` |

The architecture review measured the specs again on 2026-12-23. They had grown
to 385,869 words, 159k of them in closed epics, and epics E19 to E29 had opened
in the meantime. So F18.3 covered those epics too, and its story S18.3.11 added
a rule to keep the specs from growing back. That review's own work is now in the
area epics, such as [E33](../../E31-E40/E33-generator-core/index.md).

### How to find an old epic

The area epics took the next free IDs. The old IDs were not used again, because
the commits on `feature/v1` name them and that branch is kept. Under its table,
each area epic has one plain line such as `Replaces: E4, E15`. It leads you from
an area to the old IDs, and from there to the branch. There is no separate
mapping table. E18 itself stays on `main` as the record of the reset.

### Other repositories

The specs of pykit and ngkit, two other repositories in the rn-forge family,
cite kiln's spec IDs, so the rewrite left those citations pointing at nothing.
Those pages are theirs to fix. The plan was for each to restate the requirement
in its own words before its *cutover* (its move onto kiln) adopted from the
release 1 tag. Nothing in this epic edits another repository.

## What is still to come

Only [F18.4](F18.4-one-commit-on-main.md) is open. It freezes `feature/v1` and
puts its contents on `main` as one commit. It waits for the owner to pick it up,
and for the work its page lists as predecessors.

F18.4 is not in the scope of
[release 1](../../../../releases/R1-R10/release-1/index.md), because the owner
took it off when parking it. Release 1 still depends on it: the owner decided on
2026-11-19 that the release ships when `feature/v1` lands on `main`. The release
1 tag is to be cut from `main` after that. So there is no tag until the owner
takes up F18.4.

## Open questions

- **Where does new work on an area go once its epic is closed?** An area epic is
  `Closed` once version 1 ships. When new work on that area arrives later,
  does it go into the same epic as a `New` feature, which reopens the epic to
  `Active`, or into a new epic? The first keeps everything about an area on
  one page, but an epic that had shipped becomes active again. The second
  leaves the shipped epic closed, but spreads the area over two epics. The
  question does not block E18. It should be settled before the first feature
  after version 1.
