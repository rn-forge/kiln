# Decisions

Durable choices that constrain kiln's architecture and the repository standard
it generates. Each record holds the decision, what follows from it, and the
alternatives it rejected.

kiln's own records are at most 450 words, checked by `task lint`. That is
stricter than `_structure.md`: they carry no Background section, and only
[ADR-0028](ADR-0028.md), [ADR-0029](ADR-0029.md) and [ADR-0030](ADR-0030.md)
have an Influences section. History is in git, and explanation is in
[architecture](../architecture/index.md).

Scope, supported configurations, implementation details and migration work
belong in [specs](../specs/index.md); exact rules belong in
[the reference](../reference/standard-repo.md).

Read in order — the first two set the product's footing, the rest constrain what
it generates.

| # | Decision | Scope |
| -- | -- | -- |
| [0001](ADR-0001.md) | Ship kiln as one pinned distribution of modules | kiln and its generated repositories |
| [0002](ADR-0002.md) | Build on the rn-forge platform; keep repository policy in kiln | the rn-forge workspace |
| [0003](ADR-0003.md) | Ownership is complete or absent | generated repositories |
| [0004](ADR-0004.md) | Render only from committed configuration | renders and verification runs |
| [0005](ADR-0005.md) | Archetypes define topology; flags form independent dimensions | the archetype catalogue |
| [0006](ADR-0006.md) | Commit generated CI, and run the pinned kiln read-only | CI in generated repositories |
| [0007](ADR-0007.md) | Compose a declared public task vocabulary from modules | the task surface |
| [0008](ADR-0008.md) | Only published packages get their own docs site | the docs layout of Python repositories |
| [0009](ADR-0009.md) | A repository's specs are accepted inside that repository | every repository's specs |
| [0010](ADR-0010.md) | The canon carries an architecture baseline, as managed records | the product code of every generated repository |
| [0011](ADR-0011.md) | Work is tracked as Azure DevOps-shaped work items | the specs and releases of every generated repository, and kiln's |
| [0012](ADR-0012.md) | Every repository publishes one MkDocs site, whatever its language | the docs site of every generated repository |
| [0013](ADR-0013.md) | The docs site navigates by area tabs, and work pages open with derived summaries | the docs site of every generated repository, and kiln's |
| [0014](ADR-0014.md) | A library workspace's own members are exempt from the rn-forge dependency contract | `python-lib` repositories, and `rn-forge-deps` everywhere |
| [0015](ADR-0015.md) | `node-lib` releases its libraries as one group, and keeps Nx Cloud's two commands | `node-lib` repositories |
| [0016](ADR-0016.md) | Every archetype's CI follows one contract, planned by `kiln-devops` | the generated CI of every archetype |
| [0017](ADR-0017.md) | kiln ships the CI planner as `kiln-devops` | the generated CI of every archetype, and kiln's distribution |
| [0018](ADR-0018.md) | rn-forge dependencies are version ranges from PyPI | the rn-forge requirements kiln renders, and `rn-forge-deps` everywhere |
| [0019](ADR-0019.md) | Cutovers overlay a `kiln new` reference; `kiln init` is retired | the cutover of a repository with a pre-kiln lineage, and kiln's command set |
| [0020](ADR-0020.md) | Agent instructions live in AGENTS.md | the instruction files of every generated repository, and kiln's |
| [0021](ADR-0021.md) | Each file type has one formatter, run through quality tasks | the formatting of every generated repository, and kiln's |
| [0022](ADR-0022.md) | The root commands act on the repository; `self` acts on the tool | kiln's command set |
| [0023](ADR-0023.md) | kiln owns the releasing runbook; a repository's own release steps live beside it | the releasing runbook of every `mkdocs` repository that releases |
| [0024](ADR-0024.md) | Retired: Epic folders live in fixed ranges of ten, and kiln moves them there once | retired; see [the standard](../reference/standard-repo.md#epic-and-release-folders) |
| [0025](ADR-0025.md) | A repository with no code is the `docs-site` archetype | the archetype catalogue, and `docs-site` repositories |
| [0026](ADR-0026.md) | `sync` trims the environments; `clean` removes everything regenerable | the root verbs of every repository kiln generates, and kiln's |
| [0027](ADR-0027.md) | Retired: Release folders live in fixed ranges of ten, and kiln moves them there once | retired; see [the standard](../reference/standard-repo.md#epic-and-release-folders) |
| [0028](ADR-0028.md) | A kiln release is a tag, and the pin stays a commit | kiln's releases, and the `[kiln]` pin of every generated repository |
| [0029](ADR-0029.md) | One footprint, sized from what will be written, recovers an apply | `kiln apply`, `kiln upgrade` and every migration |
| [0030](ADR-0030.md) | kiln's composer sits in a layer above the concern modules | kiln's own packages and import contracts |
| [0031](ADR-0031.md) | Docs are written for people first, and agents read the same pages | kiln's own docs, and the pages kiln writes into other repositories |

<!-- BEGIN rn-forge kiln -->

## kiln's architecture baseline

kiln's canon decides part of this repository's product design, in
[kiln's architecture baseline](kiln/index.md). A decision here that departs from
one of those records names it, and says which part it supersedes.

<!-- END rn-forge kiln -->
