# Design — docs written for people

This page covers the whole epic: how the docs should sound, what each kind of
page looks like, and how a page is rewritten safely.
[F41.1](F41.1-voice-and-page-shapes.md) tries it on five real pages and settles
it into a writing guide and a decision record. Until then it is a proposal.

## Who we write for

Picture a developer who is good at their job and has never seen kiln. They
arrive with a question, often from a search or a link, and may read only one
page. They should not need to know the vocabulary, the history or the other
pages to follow it.

Agents read the same pages. They need the exact rules, and they get them, but
after the explanation instead of in place of it.

## How it should sound

- **Say why before what.** Start with the problem or the question, then the
  answer, then the rules.
- **Write as you would explain it to a colleague.** Use whole sentences that
  follow from one another. A list is for things that really are a list.
- **Say who does what.** "kiln rewrites the file" is clearer than "the file is
  rewritten".
- **Use ordinary words, and explain kiln's own.** Terms such as *archetype*,
  *drift* or *seeded* are explained or linked where a page first uses them.
- **Show an example** wherever a rule is hard to picture.
- **Draw it** when the reader must hold more than a few connected parts in their
  head. A diagram supports the text and never replaces it.
- **Describe today.** What changed, and when, belongs in git, in a decision
  record's context or in a spec.
- **Put exceptions last.** The common case comes first and stands by itself.

Friendly does not mean chatty, and readable does not mean longer. There is no
marketing, no jokes and no padding, and a page that is already clear is left
alone. When a sentence adds nothing the reader needs, it goes.

### An example

Story S33.4.4 before this epic:

> A second `[importlinter]` section breaks the file, so kiln does not append
> one.

The same story, rewritten:

> A repository may already have its own `.importlinter` file. kiln needs to add
> rules to it, but the format allows only one main section, and adding a second
> would break the file. So when kiln finds a file it did not start, it stops and
> explains how to mark the part that kiln may manage.

## What each kind of page looks like

| Page | What the reader meets, in order |
| -- | -- |
| README | What kiln does for you, the shortest way to try it, then where to go next |
| Guide | The task, a worked example, then the variations |
| Architecture | The idea in a few paragraphs, a diagram where it helps, how it works, then the details and exceptions |
| Reference | A short plain summary at the top of each section, then the complete rules and tables |
| Runbook | When you need it, what you will have at the end, then the steps, each with what you should see |
| Decision | The situation and the problem, what we decided, what it costs us, and what else we considered |
| Epic | What this part of kiln is for and why it exists, then its features |
| Feature | The problem, what the feature does about it, then its stories |
| Story | Who needs what and why, in a few sentences, then the acceptance list |
| Release | What the release means for someone using kiln, then its scope and criteria |

On epic, feature and release pages the introduction comes first, then the
metadata table and the derived table. The tables themselves do not change, and
neither do the IDs, states, dates and keys, because the board is built from
them.

A closed feature keeps its explanation. It loses only what was for the builder:
build steps, code and progress notes.

## What rewritten means

Stories in this epic say that a page is *rewritten*. That always means all of
the following:

1. It follows the writing guide and the shape for its kind of page.
1. It still says everything that matters. Every rule, number, command, path and
   rejected alternative is still there, or has moved to a page it links to. A
   fact dropped on purpose is listed in the story's review with the reason.
1. It promises nothing new. Where the page and the code disagree, the code is
   right about what happens, and a behaviour that looks wrong is reported to
   the owner, not fixed here.
1. Its headings keep their anchors, or every link to a changed one is updated.
1. A cold reader understands it. Someone who has not seen the old page, and is
   given only the new one, can say what it is about, why it matters and what
   to do with it. The reviewer checks their answers against the old page.

On a closed story, an acceptance line may be reworded so that it is easier to
read. It must still promise exactly what it promised when the story closed. The
command blocks under `## Acceptance` stay as they are, because they record what
was run.

## How a page is rewritten

One writer takes a small group of related pages, so that they read as one piece.
The writer reads the old page, the pages it links to and the code it describes,
then writes the new page from that understanding. Editing sentence by sentence
tends to keep the old structure, which is most of the problem.

Before writing, the writer notes who has each problem, what goes wrong without
the feature and why each rule is the way it is. A reason comes from the old
page, a decision or the code. Where none of them gives one, the page leaves it
out.

Then two separate reviews follow, because they catch different mistakes:

- **The facts review** has both versions. It starts from the comparison that
  [S41.2.2](F41.2-tests-check-facts.md) prints, and looks for anything lost,
  changed or invented.
- **The cold read** has only the new page. The reader has a fresh context and
  answers the questions in
  [the writing guide](../../../../guides/writing-docs.md#checking-your-page).
  They quote every term nobody explained, every sentence they read twice,
  every reason that comes late or is missing, and every summary that claims
  too much.

The writer fixes what the reviews found, once. A page that still fails goes to a
stronger model or to the owner, not into another round.

The owner reads the five pilot pages, and later a sample from each feature.

## In what order

```mermaid
flowchart LR
    tests["F41.2<br/>Tests check facts"] --> voice["F41.1<br/>Voice and page shapes"]
    voice --> pages
    subgraph pages["The rewrite"]
        direction TB
        front["F41.3 Front door"]
        arch["F41.4 Architecture"]
        ref["F41.5 Reference"]
        run["F41.6 Runbooks"]
        adr["F41.7 Decisions"]
        specs["F41.8 Epics, features, stories"]
        board["F41.9 Board and releases"]
        rendered["F41.10 Pages kiln renders"]
    end
    pages --> final["F41.11<br/>The final read"]
    final --> others["F41.12<br/>Other repositories"]
```

The first two stories of F41.1 can start alongside F41.2. The pilot waits for
both. After it, most rewrite features touch different files and can run side by
side. Where two stories share a page, or one builds on the other, the later
story names the earlier one under **Depends on**:

- The standard waits for the decisions, because reasons move from it into them.
- The templates wait for kiln's own `AGENTS.md` and runbooks.
- The changelog is edited last, once every other story has added its line.
