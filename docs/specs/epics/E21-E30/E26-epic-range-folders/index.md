# E26 — Epic range folders

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-11 |
| **Closed Date** | 2026-12-19 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F26.1 — Epics live in range folders](F26.1-epics-live-in-range-folders.md) | Closed | release-1 | 2 Closed |
| [F26.2 — The epic list shows open epics by status](F26.2-epic-list-by-status.md) | Closed | release-1 | 1 Closed |
| [F26.3 — Releases live in range folders](F26.3-releases-live-in-range-folders.md) | Closed | release-1 | 2 Closed |

<!-- END derived features -->

Decisions: [ADR-0024](../../../../adr/ADR-0024.md) (accepted 2026-12-11),
[ADR-0027](../../../../adr/ADR-0027.md) (accepted 2026-12-19)

Epic folders move into fixed ranges of ten,
`docs/specs/epics/E<a>-E<b>/E<n>-<slug>/`, so the top level of `epics/` stays
short as epics pile up. An epic's path follows from its number and never
changes. The specs sidebar groups by those folders, as it already groups by
range, and `epics/index.md` adds a By status view above its range tables.

[F26.1](F26.1-epics-live-in-range-folders.md) changes the layout. It covers
kiln's loader, sidebar, derived regions and doctor, a one-time move that
`kiln apply` makes, the standard's text, and kiln's own tree.
[F26.2](F26.2-epic-list-by-status.md) adds the By status view.
[F26.3](F26.3-releases-live-in-range-folders.md) does the same for release
folders, `docs/releases/R<a>-R<b>/release-<n>/`, with `release-0/` kept at the
top ([ADR-0027](../../../../adr/ADR-0027.md)).

Every other repository moves when it next runs `kiln upgrade` or
`task kiln:apply` on a kiln that carries F26.1. No adoption feature is needed:
the move runs inside `apply`, and the gate `kiln upgrade` runs afterwards fails
on a flat tree.

F26.1 and F26.2 closed 2026-12-11: F26.1's acceptance block passed on
`feature/v1` at `53753272` (3468 tests, strict docs build, idempotent
`task kiln:apply`), and S26.2.1's gate passed. F26.3 reopened the epic on
2026-12-19.

## Context

The tree is the inventory: every epic keeps its folder once it is `Closed`. A
repository with about fifty epic folders, almost all of them `Closed`, found two
problems:

- **The folder tree:** the editor and `ls` list every epic folder, so the few
  open ones are buried. The names sort as text: E1, E10, E11, …
- **The links:** nearly three hundred links point into epic folders, from ADRs,
  reference and architecture pages, release pages and other epics. Any layout
  that moves an epic after it is created rewrites them each time.

The specs sidebar already groups epics into ranges of ten (`_work_entry`,
`src/rn_forge/kiln/modules/docs/nav.py:112`), and so does the epic list
(`render_epics`, `src/rn_forge/kiln/modules/docs/work/render.py:228`). Neither
range exists as a folder on disk. kiln's own tree has 25 epics, so it moves into
`E1-E10/`, `E11-E20/` and `E21-E30/`.

## Considered and rejected

The alternatives are in [ADR-0024](../../../../adr/ADR-0024.md):
`epics/closed/`, a folder per release, an Open sidebar section, zero-padded
numbers, and a separate command for the move.

- **`ideas/` in range folders too.** Ideas are a single page and a few pages
  beside it, so this is not needed now.
