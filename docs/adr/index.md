# Decisions

Some of kiln's rules look odd until you know what went wrong without them. Each
page listed here explains one choice that shapes kiln or the repositories it
makes: the situation at the time, what we decided, what it costs, and what else
we considered. Read one when you wonder why something is done this way, or
before you change it.

You do not need them to use kiln. How it works today is in
[architecture](../architecture/index.md), and the exact rules are in
[the standard](../reference/standard-repo.md).

## Read these first

The others are easier to follow once you know these four. They take a repository
from its first choice to its checks in CI.

1. [ADR-0005](ADR-0005.md): what kinds of repository kiln makes. The kind you
   choose decides its layout, its tools and how it releases.
1. [ADR-0004](ADR-0004.md): where a repository's choices are written down, and
   why kiln never guesses them.
1. [ADR-0003](ADR-0003.md): which files are kiln's and which are yours. This is
   the one to know before you edit a file kiln wrote.
1. [ADR-0006](ADR-0006.md): how CI checks a repository with kiln, and why a new
   kiln cannot break it unannounced.

## What kiln is

| # | What it settles | Title |
| -- | -- | -- |
| [0001](ADR-0001.md) | kiln is one Python package that holds the generator, its templates and its checks. Each repository names the one exact version it runs, which is its *pin*. | Ship kiln as one pinned distribution of modules |
| [0002](ADR-0002.md) | kiln is one of the rn-forge projects. Their tools share code through the libraries of one of them, pykit, and never import each other. Rules about how a repository is set up live in kiln. | Build on the rn-forge platform; keep repository policy in kiln |
| [0030](ADR-0030.md) | Inside kiln, the code that puts the parts together sits in a layer above the parts. `task lint` fails on an import that points up. | kiln's composer sits in a layer above the concern modules |

## What kiln writes, and what stays yours

| # | What it settles | Title |
| -- | -- | -- |
| [0003](ADR-0003.md) | A file, or a marked part of one, has a single owner: kiln or you, never both. Everything it does not own is yours to edit. | Ownership is complete or absent |
| [0004](ADR-0004.md) | kiln reads your choices from one committed file, `.rn-forge/kiln/config.toml`. It never guesses them from your other files or takes them from your machine. | Render only from committed configuration |
| [0029](ADR-0029.md) | Before kiln writes, it lists every path it will change. If it fails partway, it puts those files back and touches no others. | One footprint, sized from what will be written, recovers an apply |
| [0010](ADR-0010.md) | kiln also gives your product code a starting design, as records in `docs/adr/kiln/`. To depart from one, you write a decision of your own and leave the record alone. | The canon carries an architecture baseline, as managed records |

## Kinds of repository

| # | What it settles | Title |
| -- | -- | -- |
| [0005](ADR-0005.md) | A repository's kind, its *archetype*, fixes its layout, tools and way of releasing. Settings called *flags* choose options within that, such as the backend framework. | Archetypes define topology; flags form independent dimensions |
| [0025](ADR-0025.md) | A repository that holds only documents has an archetype of its own, with no package, tests or release. | A repository with no code is the `docs-site` archetype |

## Commands and formatting

| # | What it settles | Title |
| -- | -- | -- |
| [0007](ADR-0007.md) | You run everything through one command-line tool, `task`, and each archetype has a fixed set of public commands. You add your own through configuration, not by editing the files kiln writes. | Compose a declared public task vocabulary from modules |
| [0026](ADR-0026.md) | `task sync` updates what is installed and tidies the caches, as often as you like. `task clean` removes everything that can be regenerated, and asks first. | `sync` trims the environments; `clean` removes everything regenerable |
| [0022](ADR-0022.md) | kiln's main commands, such as `kiln upgrade`, act on the repository. Those under `kiln self` act on the kiln installed on your machine. | The root commands act on the repository; `self` acts on the tool |
| [0021](ADR-0021.md) | No file type has two formatters. YAML is formatted by `google-yamlfmt` in every repository, including the files kiln owns. | Each file type has one formatter, run through quality tasks |

## CI and releasing

| # | What it settles | Title |
| -- | -- | -- |
| [0006](ADR-0006.md) | kiln writes the CI workflows and you commit them. CI checks the repository with the pinned kiln and never changes a generated file. | Commit generated CI, and run the pinned kiln read-only |
| [0016](ADR-0016.md) | Every repository has one workflow with the same stages, and one required check, `ci-ok`. A repository that releases publishes only from the default branch, after every check has passed. | Every archetype's CI follows one contract, planned by `kiln-devops` |
| [0017](ADR-0017.md) | The program that decides what CI tests and releases, `kiln-devops`, ships inside kiln. So it changes together with the workflow that calls it. | kiln ships the CI planner as `kiln-devops` |
| [0014](ADR-0014.md) | A repository of Python libraries tests the packages a change affects and releases them in dependency order. kiln limits which rn-forge libraries a repository may depend on, but the packages in such a repository may depend on each other. | A library workspace's own members are exempt from the rn-forge dependency contract |
| [0015](ADR-0015.md) | A repository of Node libraries releases them all together under one version, unless it chooses to release each alone. Two commands of Nx Cloud, the service that spreads its tests over several machines, are the only CI steps outside `task`. | `node-lib` releases its libraries as one group, and keeps Nx Cloud's two commands |
| [0023](ADR-0023.md) | In a repository that releases, kiln writes the guide to releasing, `releasing.md`, and keeps it current. Steps that only your repository has go in `releasing-repo.md`, beside it. | kiln owns the releasing runbook; a repository's own release steps live beside it |

## Versions, upgrades and moving to kiln

| # | What it settles | Title |
| -- | -- | -- |
| [0028](ADR-0028.md) | Each kiln release is a git tag, so you can compare versions by name. Your pin is still a commit, because a tag can be moved. | A kiln release is a tag, and the pin stays a commit |
| [0018](ADR-0018.md) | kiln writes each rn-forge dependency once, as a range of versions from PyPI that stops before the next breaking release. After that, the line is yours, and kiln never changes it. | rn-forge dependencies are version ranges from PyPI |
| [0019](ADR-0019.md) | To move an existing repository onto kiln, you lay a new one made by `kiln new` over a branch and review one diff. No command converts it in place. | Cutovers overlay a `kiln new` reference; `kiln init` is retired |

## Docs and agent instructions

| # | What it settles | Title |
| -- | -- | -- |
| [0031](ADR-0031.md) | Pages are written for a person who has never seen kiln. Agents read the same pages, and find the exact rules after the explanation. | Docs are written for people first, and agents read the same pages |
| [0012](ADR-0012.md) | Every repository has a docs site built with MkDocs, even when its code is not Python. | Every repository publishes one MkDocs site, whatever its language |
| [0013](ADR-0013.md) | Each area of the docs is a tab with its own sidebar. kiln builds the summary tables on epic and feature pages, so nobody keeps them up to date by hand. | The docs site navigates by area tabs, and work pages open with derived summaries |
| [0008](ADR-0008.md) | In a repository of Python libraries, each published package also has a docs site that must make sense alone. Other Python repositories have only the one site. | Only published packages get their own docs site |
| [0020](ADR-0020.md) | Instructions for coding agents go in `AGENTS.md`, and `README.md` is for people. No paragraph is in both. | Agent instructions live in AGENTS.md |

## Planning work

| # | What it settles | Title |
| -- | -- | -- |
| [0011](ADR-0011.md) | Work is written as epics, features and stories in the repository, shaped like those of Azure DevOps so that it could move there. A repository can switch this off. | Work is tracked as Azure DevOps-shaped work items |
| [0009](ADR-0009.md) | A story can be checked as done inside the repository that holds it. Work in another repository is never part of its acceptance. | A repository's specs are accepted inside that repository |

## Retired

These two rules still hold, but they say where files go and do not shape kiln's
design, so they are now part of
[the standard](../reference/standard-repo.md#epic-and-release-folders).

| # | What it settles | Title |
| -- | -- | -- |
| [0024](ADR-0024.md) | Each epic's folder sits in a folder for its range of ten, such as `E1-E10/`. | Epic folders live in fixed ranges of ten, and kiln moves them there once |
| [0027](ADR-0027.md) | Each release's folder sits in a folder for its range of ten, such as `R1-R10/`. | Release folders live in fixed ranges of ten, and kiln moves them there once |

## Adding a decision

`docs/adr/_structure.md` says what counts as a decision and how to number and
write one. Add the new record to the group above where a newcomer would look for
it. A test fails if a record is missing from this page or listed twice.

The records in this list, which are about kiln itself, are stricter than that
page asks:

- An accepted record is at most 450 words in all, which `task lint` checks.
- It has no Background section. Older history is in git.
- Only [ADR-0030](ADR-0030.md) has an Influences section. The others link what
  they constrain where they mention it.

Scope, supported configurations, implementation details and migration work
belong in [specs](../specs/index.md). Exact rules belong in
[the standard](../reference/standard-repo.md).

<!-- BEGIN rn-forge kiln -->

## kiln's architecture baseline

kiln, the tool that generates this repository's standard files, also comes with
some design decisions for the code you write here, such as where settings are
read and how errors are raised. They follow from the kind of repository this is,
not from what your product does, and give the first feature a structure to start
from. [kiln's architecture baseline](kiln/index.md) lists them, and they bind
this repository as its own decisions do.

To depart from one, write a decision of your own that names the record and says
which part of it yours supersedes. Leave kiln's record as it is, because kiln
owns those files and `task lint` fails on an edit.

<!-- END rn-forge kiln -->
