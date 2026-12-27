# The docs model

What kiln does with a repository's documentation: the one site, its navigation,
the work items, what specs may depend on and the instruction files. The
decisions are [ADR-0009](../adr/ADR-0009.md), [ADR-0011](../adr/ADR-0011.md),
[ADR-0012](../adr/ADR-0012.md), [ADR-0013](../adr/ADR-0013.md) and
[ADR-0020](../adr/ADR-0020.md); the rules are in
[the standard](../reference/standard-repo.md) and each area's `_structure.md`.

## One site

Every repository builds one MkDocs site, run through `uv`, whatever its
language. A Node repository therefore carries a root `pyproject.toml` for the
docs tooling. Python API pages come from mkdocstrings. A `node-lib` repository
assembles Compodoc output under `api/` and Storybook output under `storybook/`
in the built site, and a project whose output is missing fails the assembly,
because MkDocs does not check links inside that HTML. A `python-lib` repository
includes each package's own site; see
[package docs sites](../reference/standard-repo.md#package-docs-sites).

kiln renders `mkdocs.yml` whole, and the nav is the one part of it that changes
between applies. The hash that `state.json` records for it leaves the nav out,
so regenerating the nav is not drift and any other edit is.

A `python-lib` repository publishes each released package's site by version, and
builds the root site around the published trees. One CI job does both, because
two Pages deploys in one push race each other.

mdformat formats every Markdown file, and a Prettier repository ignores `*.md`,
so two formatters never rewrite one file; see [formatting](formatting.md).

## Navigation

`docs/_areas.yml` lists the areas. It is seeded and then the repository's, so it
can add an area kiln never heard of. Each area is a top tab with its own
sidebar, and its `index.md` is the tab's page. `task docs:generate` derives the
nav from the manifest and the tree and writes it into a fenced region of
`mkdocs.yml`, so nobody edits it by hand and `task lint` fails when it is stale.

The specs sidebar has the board, the epic list, then every epic in a
[fixed range of ten](../reference/standard-repo.md#epic-and-release-folders),
with its features and design. Ranges are fixed by number, so an epic never moves
as others are added, though a range may be partly empty. Releases and decisions
keep their index page as the way in.

## Work items

Epics, features and stories follow Azure DevOps's Agile process, so a later move
to its boards is a field mapping. Each repository's `specs/_structure.md` and
`releases/_structure.md` state the states, tables and keys. A feature's
`Iteration` is the only record of its release, so scope is written once. A
release has its own `Status`, because it closes on scope and not on a date.

`task docs:generate` writes the spec board, the epic list, each epic's feature
table, each feature's story table and each release page's scope table from those
pages, and the same pass validates their metadata. A repository needs no script
of its own. Ideas not agreed as work live in `specs/ideas/`, with a row each in
its `index.md` and a page of their own when a row cannot hold them; promoting
one deletes the page and the row. `kiln doctor` reports an `ideas.md` left
beside the folder and an idea page the index does not link.

Epics hold the work and the reasoning behind it; what the product does now is
described in `architecture/`.

`[docs] work = false` turns the model off; what that removes is in
[the work-item switch](../reference/standard-repo.md#the-work-item-switch). The
area tabs do not depend on it.

## Acceptance stays inside the repository

Every acceptance line can be checked in the repository that holds it, with a
test building any host it needs in a temporary directory. Another repository
appears only as a version pin, at most with an entry criterion observable from
outside it, such as a published tag. Restating its stories or status, or keeping
a handoff page for it to cite, goes stale without any check seeing it. The rule
is seeded into each `specs/_structure.md` under "Writing acceptance".

## Instruction files

The files are split by audience, so one paragraph has one home. `README.md` is
for people. `AGENTS.md` is for agents, being the name many tools read; its body
is the repository's, and kiln seeds none of it. The first `apply` inserts kiln's
fenced block, creating the file if it is absent. The block links the README and
the docs rules and index, which is how an agent reading a fresh file finds the
rest.

`CLAUDE.md` is the repository's. kiln never writes it; agentkit adds its own
block, which carries the `@AGENTS.md` import so that Claude Code loads the same
text. The docs checks read only kiln's block, so editing a body never fails
them.
