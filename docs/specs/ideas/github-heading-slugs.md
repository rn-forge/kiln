# Heading links that work on GitHub too

[Back to the ideas](index.md)

A link to a section needs the heading's *slug*, the form of it that goes after
the `#`. MkDocs, which builds the docs site, and GitHub make different slugs
from the same heading. MkDocs turns a run of spaces and hyphens into one hyphen.
GitHub drops the em dash and keeps each space as a hyphen. For
`## S1.2.6 — Upgrade Nx to the pin`:

| Where | Slug |
| -- | -- |
| MkDocs, by default | `#s126-upgrade-nx-to-the-pin` |
| GitHub, and VS Code's preview | `#s126--upgrade-nx-to-the-pin` |

Epics, features and stories all have headings of the form `ID — Title`, so every
link to one works in only one of the two places. This was seen in a generated
repository.

The generated `mkdocs.yml` could tell MkDocs to make GitHub's slugs:

```yaml
markdown_extensions:
  - toc:
      slugify: !!python/object/apply:pymdownx.slugs.slugify
        kwds: { case: lower }
```

**What it costs.** Each repository on kiln would have to change its existing
links to the form with two hyphens. That is a mechanical replacement, and kiln
could do it with a command, or report the old links in `kiln doctor`.

**Rejected:** leaving the em dash out of the headings, because that renames many
of them.
