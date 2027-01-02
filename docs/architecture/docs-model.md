# The docs model

Documentation goes wrong quietly. A page is added and nobody links it, a status
is copied to a second page and only one copy is updated, or a rule is repeated
in three files that slowly come to disagree. So in every repository it
generates, kiln builds one docs site, works out from the pages whatever it can,
and checks the result.

You write pages under `docs/`. This is how one reaches the site:

```mermaid
flowchart TD
    page["You write a page<br/>under docs/"] --> generate["task docs:generate<br/>adds it to the navigation and<br/>rebuilds the summary tables"]
    generate --> check["On your pull request, CI checks<br/>the docs and builds the site"]
    check -->|"a link is broken or<br/>a derived region is out of date"| page
    check -->|"it passes and you merge"| deploy["The docs job in CI<br/>publishes the site to GitHub Pages"]
```

`task lint` and `task docs:build` run the same checks and the same build on your
machine. The rest of this page explains the site, its navigation, the pages that
track work, what those pages may depend on, and the instruction files beside
`docs/`. A *derived region*, such as the navigation, is a part that kiln builds
from your pages. You run the command and commit the result with the page. The
rules themselves are in [the standard](../reference/standard-repo.md) and in the
`_structure.md` file of each area, a top-level folder of `docs/`. Files whose
names start with `_` are not published.

## One site

If each language's tools published a site of their own, readers would have no
single way in, and nothing would check the links between the sites. So every
repository builds one site with MkDocs, whatever its language
([ADR-0012](../adr/ADR-0012.md)). MkDocs is a Python tool that kiln runs through
`uv`, which is why even a Node repository has a `pyproject.toml` at its root.

kiln writes the whole of `mkdocs.yml`, and an edit you make there is *drift*, a
change to a file that kiln owns, which `task lint` reports. The navigation
inside it is the exception, because it changes whenever you add a page. kiln
leaves it out of the hash that it records in `.rn-forge/kiln/state.json`, so
regenerating it is not drift.

mdformat formats every Markdown file. In a repository that also uses Prettier,
Prettier ignores `*.md`, so two formatters never rewrite the same file. See
[formatting](formatting.md).

What else the site holds depends on the kind of repository:

- **Python code.** mkdocstrings builds the API pages from the code.
- **A `node-lib` repository.** Compodoc writes the API reference and Storybook
  shows the components. kiln copies their output into the built site, under
  `api/` and `storybook/`. MkDocs does not check links inside that HTML, so
  kiln makes one check of its own: if a project's output is missing, putting
  the site together fails.
- **A `python-lib` repository.** Each package has a site of its own, included in
  the root site
  ([package docs sites](../reference/standard-repo.md#package-docs-sites)).
  Each released package's site is published by version, and the root site is
  built around those. One CI job publishes the package sites and the root
  site, because two GitHub Pages deploys from one push would race each other.

## Navigation

A navigation that someone edits by hand goes stale, so kiln builds it. You list
the areas of the docs in `docs/_areas.yml`. kiln writes that file once and then
it is yours, so you can add an area that kiln has never heard of.

Each area is a tab at the top of the site with its own sidebar, and the area's
`index.md` is the page the tab opens ([ADR-0013](../adr/ADR-0013.md)).
`task docs:generate` reads the areas and the pages, and writes the navigation
into `mkdocs.yml`, between two marker comments. `task lint` fails when that part
is out of date.

Three areas do not list their pages one by one in the way the others do:

- **Specs** shows the spec board, then the list of epics, then every epic with
  its features and design. Epics are grouped in
  [fixed ranges of ten](../reference/standard-repo.md#epic-and-release-folders).
  A range can be partly empty, but an epic never moves when others are
  added.
- **Releases** and **Decisions** show only their index page, which links the
  rest.

## Work items

A status that is written in two places soon differs between them. So by default
kiln expects each fact about planned work to be written once, on the page it
belongs to, and builds every overview from those pages
([ADR-0011](../adr/ADR-0011.md)).

Work is divided into epics, features and stories. They follow Azure DevOps's
Agile process, so that moving to its boards later would only mean matching
fields. The states, tables and keys are set out in each repository's
`docs/specs/_structure.md` and `docs/releases/_structure.md`.

- A feature's `Iteration` is the only record of which release it is in.
- A release has a `Status` of its own, because it closes when its scope is done
  and not on a date.

From these pages, `task docs:generate` writes the spec board, the epic list,
each epic's table of features, each feature's table of stories and each
release's scope table. It checks the pages' metadata at the same time. You need
no script of your own for this.

An idea that nobody has agreed to build goes in `docs/specs/ideas/`. It gets a
row in the folder's `index.md`, and a page as well if the row is too small for
it. When the idea becomes agreed work, you carry it into the new epic or feature
and delete both. `kiln doctor` reports an idea page that the index does not
link, and an `ideas.md` left beside the folder.

Epics hold the work and the reasoning behind it. What the product does today is
described in `docs/architecture/`.

If you track work elsewhere, set `work = false` in the `[docs]` table of
`.rn-forge/kiln/config.toml`. The specs and releases tabs then leave the
navigation, and the other tabs stay.
[The work-item switch](../reference/standard-repo.md#the-work-item-switch) lists
everything that changes.

## Acceptance stays inside the repository

A story's acceptance lines say what must be true for it to be done. If one of
them depends on another repository, that repository can change and make the line
wrong, and no check here would notice. So every line can be checked in the
repository that holds it ([ADR-0009](../adr/ADR-0009.md)). If a check needs a
host, such as an application, a test builds one in a temporary directory.

Another repository appears only as a pinned version. At most, it adds a
condition for starting the work that anyone can see from outside that
repository, such as a published tag. For the same reason, you do not repeat its
stories or their status, or keep a handoff page for it to cite.

kiln writes this rule into `docs/specs/_structure.md`, under "Other
repositories". While work items are on, kiln owns that file and keeps it up to
date. If you turn them off, a file that is already there stays, and kiln no
longer updates or checks it.

## Instruction files

People and coding agents need different instructions, and a paragraph kept in
two files soon differs between them. So each file at the root has one audience,
and each paragraph has one home ([ADR-0020](../adr/ADR-0020.md)).

- **`README.md`** is for people.
- **`AGENTS.md`** is for agents, because that is the name many tools read. What
  it says is up to you, except for one block, between two marker comments,
  that kiln owns. The first `kiln apply` adds the block and creates the file
  if there is none. The block links the README, the docs rules and
  `docs/index.md`, so an agent that opens a new repository can find the rest.
- **`CLAUDE.md`** is yours, and kiln never writes it. Claude Code reads this
  file, so it needs the line `@AGENTS.md` to load the same text. Add the line
  yourself, unless you use agentkit, a separate tool that sets up coding
  agents and adds it for you.

kiln's docs checks read only kiln's block in `AGENTS.md`, so nothing you write
around it can make them fail.
