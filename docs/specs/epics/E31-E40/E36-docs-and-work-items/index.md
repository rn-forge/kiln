# E36 — Docs and work items

A repository's documentation goes wrong quietly. A page is added and nobody can
find it, a link breaks, or a feature is finished but the release page still says
it is open. This part of kiln gives every repository one documentation site and
one set of rules for what goes in it. It builds what can be worked out from the
pages, such as the navigation and the status tables, and checks that your pages
keep to the rules a program can judge.

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-26 |
| **Closed Date** | 2026-12-29 |

Replaces: F11.1, F11.2, F11.3, F11.4, F11.5, F13.1, F13.2, F13.3, F13.4, F14.1,
F14.2, F16.2, F16.10, F19.2, F19.3, F20.1, F20.2, F26.1, F26.2, F26.3, F28.12,
F30.2, F30.5

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F36.1 — The site configuration](F36.1-site-configuration.md) | Closed | release-1 | 3 Closed |
| [F36.2 — Navigation and areas](F36.2-navigation.md) | Closed | release-1 | 5 Closed |
| [F36.3 — Docs rules and checks](F36.3-rules-and-checks.md) | Closed | release-1 | 4 Closed |
| [F36.4 — Package docs sites](F36.4-package-sites.md) | Closed | release-1 | 5 Closed |
| [F36.5 — Work items](F36.5-work-items.md) | Closed | release-1 | 5 Closed |
| [F36.6 — Derived tables](F36.6-derived-regions.md) | Closed | release-1 | 4 Closed |
| [F36.7 — Instruction files](F36.7-instruction-files.md) | Closed | release-1 | 4 Closed |
| [F36.8 — Acceptance without scripts](F36.8-acceptance-without-scripts.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

The features divide the work like this:

- [F36.1](F36.1-site-configuration.md) is `mkdocs.yml`, the file that configures
  the site, and [F36.2](F36.2-navigation.md) is the navigation in it.
- [F36.3](F36.3-rules-and-checks.md) covers the rules for what belongs where,
  and the checks that hold your pages to them.
- [F36.4](F36.4-package-sites.md) gives each package of a library repository a
  site of its own.
- [F36.5](F36.5-work-items.md) covers how epics, features, stories and releases
  are written down, and [F36.6](F36.6-derived-regions.md) the tables kiln
  builds from them. [F36.8](F36.8-acceptance-without-scripts.md), still to be
  built, changes one of the rules: a feature's acceptance holds no script.
- [F36.7](F36.7-instruction-files.md) covers `README.md` and `AGENTS.md`, the
  files that lead a person or an agent to all of this.

[The docs model](../../../../architecture/docs-model.md) explains how the parts
fit together today. The decisions behind them are:

- [ADR-0008](../../../../adr/ADR-0008.md): only published packages get their own
  site.
- [ADR-0009](../../../../adr/ADR-0009.md): everything a repository's specs
  promise can be checked in that repository, without looking at another one.
- [ADR-0011](../../../../adr/ADR-0011.md): work is tracked in the shape Azure
  DevOps uses.
- [ADR-0012](../../../../adr/ADR-0012.md): every repository has one MkDocs site,
  whatever its language.
- [ADR-0013](../../../../adr/ADR-0013.md): the site has a tab for each area, and
  work pages open with a summary.
- [ADR-0020](../../../../adr/ADR-0020.md): instructions for agents live in
  `AGENTS.md`.

The layout of epic and release folders is in
[the standard](../../../../reference/standard-repo.md#epic-and-release-folders),
which replaced [ADR-0024](../../../../adr/ADR-0024.md) and
[ADR-0027](../../../../adr/ADR-0027.md).
