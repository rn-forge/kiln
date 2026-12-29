# E41 — Docs written for people

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-27 |
| **Closed Date** | 2026-12-28 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F41.1 — A voice and a shape for every page](F41.1-voice-and-page-shapes.md) | Closed | release-1 | 4 Closed |
| [F41.2 — Tests that check facts, not phrases](F41.2-tests-check-facts.md) | Closed | release-1 | 2 Closed |
| [F41.3 — The front door](F41.3-front-door.md) | Closed | release-1 | 3 Closed |
| [F41.4 — Architecture pages that explain](F41.4-architecture.md) | Closed | release-1 | 3 Closed |
| [F41.5 — A reference you can read as well as search](F41.5-reference.md) | Closed | release-1 | 4 Closed |
| [F41.6 — Runbooks you can follow under pressure](F41.6-runbooks.md) | Closed | release-1 | 2 Closed |
| [F41.7 — Decisions that tell their story](F41.7-decisions.md) | Closed | release-1 | 4 Closed |
| [F41.8 — Epics, features and stories people can read](F41.8-epics-features-stories.md) | Closed | release-1 | 12 Closed |
| [F41.9 — The board, the releases and the ideas](F41.9-board-and-releases.md) | Closed | release-1 | 2 Closed |
| [F41.10 — The pages kiln writes into other repositories](F41.10-rendered-pages.md) | Closed | release-1 | 3 Closed |
| [F41.11 — The final read](F41.11-final-read.md) | Closed | release-1 | 1 Closed |
| [F41.12 — Other repositories can do the same](F41.12-other-repositories.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

kiln's docs are correct, but they read as if a machine wrote them for another
machine. This epic rewrites all of them, from the README to the closed stories,
so that a person can open any page, understand what it is about and why it
matters, and only then meet the details. It also changes the rules and templates
that produced the current style, so that new pages, and the pages kiln writes
into other repositories, come out readable too.

[The design](design.md) says how the pages should read, what each kind of page
looks like, and how a page is rewritten without losing a fact.

## Context

The owner asked for this on 2026-12-27, while reviewing the docs before release
1\.
[F18.15](../../E11-E20/E18-kiln-simplification/F18.15-docs-a-new-reader-can-follow.md)
had just made the docs accurate. Its checks were tests and searches, which can
show that a command works but not that a paragraph makes sense.

A review of the whole tree that day found causes, not only symptoms:

| What the review found | Why it happens |
| -- | -- |
| On an epic or feature page, the first sentence of prose is typically on line 24, below two tables | The work-item format puts both tables first |
| 81 of 358 stories go straight from their state to a checklist | The spec standard asks a story only for acceptance |
| Closed features say what was promised, but rarely what problem they solved | The standard deletes the context when a feature closes |
| No decision record says what situation led to the decision | Records open with the decision, and kiln caps them at 300 words |
| There is no Mermaid diagram anywhere in `docs/`, though the site supports them | Nothing asks for one |
| The docs home sends every reader to the spec board first | It was written as a starting point for agents |
| There is no guide to using kiln | The one guide is about developing it |
| Current pages carry old news, such as "The old `init` command is gone" | Revisions were added to the text instead of replacing it |

Rewording the pages without changing the rules would not last, because the next
closed feature would be cut back to a checklist.

This revises one decision behind
[E18](../../E11-E20/E18-kiln-simplification/index.md), which kept the spec
format and only cut the prose inside it. The IDs, the states, the metadata keys
and the derived tables still stay. What changes is where the prose goes and how
much of it there is.

### What the owner decided

On 2026-12-27 the owner confirmed the plan:

- The work belongs to release 1, and lands before
  [F18.4](../../E11-E20/E18-kiln-simplification/F18.4-one-commit-on-main.md)
  squashes the branch, so that `main` starts with the readable docs.
- Closed epics, features and stories are rewritten too, not only open ones.
- An introduction may sit above a page's metadata table.
- A decision record may grow when that helps a person understand it, up to 450
  words. It must still be clean and clear: the extra room is for the context
  the records lack today, and a record that is clear at 200 words stays at
  200\.
- The pages kiln writes into other repositories are included. Pages those
  repositories already own are rewritten by the repositories themselves, with
  a procedure that kiln ships ([F41.12](F41.12-other-repositories.md)).

## Considered and rejected

- **Rewrite only the pages newcomers read first.** The owner reads the decisions
  and specs as well, and finds them just as mechanical.
- **Keep two versions, one for people and one for agents.** They would drift
  apart. Agents read clear prose perfectly well, and the briefs already hold
  what only an implementer needs.
- **Enforce the style with a readability score or a prose linter.** A page can
  score well and still explain nothing. A person, or a reader with no other
  context, judges each page instead.
- **Rewrite other repositories' pages with a migration.** A migration makes the
  same mechanical change everywhere. It cannot know why a decision was made or
  what a feature is for, and those pages belong to their repositories.
