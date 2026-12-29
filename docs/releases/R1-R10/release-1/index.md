# Release 1 — kiln generates and self-hosts the Python and web archetypes

|  |  |
| -- | -- |
| **Status** | in progress |

kiln renders `python-app`, `python-tool` and `python-lib` from authored
templates, creates and ships the FastAPI web cells (`python-web-api`, and
`python-web-app` with an Angular frontend), and regenerates its own repo. It
proves that `python-lib`, with its package docs sites, can host pykit (F6.1):
adopting pykit exercises the scaffolding, seeding, CI, docs and tasks end to
end. It also carries kiln's architecture baseline (E12) and the web app's
generated API client (F5.5), moved in from [release-2](../release-2/index.md) on
2026-11-19.

## Entry criteria

- [Release 0](../../release-0/index.md) shipped — **met** 2026-09-12.
- pykit's lifecycle surface has landed (upstream work) — before
  [F31.1](../../../specs/epics/E31-E40/E31-archetypes/F31.1-catalogue-and-selectors.md).
- The CI shape is decided ([ADR-0006](../../../adr/ADR-0006.md)).
- `rn-forge-fastapi` is implemented in pykit, and the web packages resolve from
  outside the pykit workspace.
- Django is deferred; FastAPI is the only shipped backend
  ([ADR-0005](../../../adr/ADR-0005.md)).

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F18.1 — Tests named by behaviour](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.1-tests-named-by-behaviour.md) | E18 | Closed |
| [F18.2 — Spec IDs out of the code and the docs outside the specs](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.2-ids-out-of-code-and-docs.md) | E18 | Closed |
| [F18.3 — One epic per area](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.3-area-epics.md) | E18 | Closed |
| [F18.5 — Tests that survive a refactor](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.5-tests-survive-a-refactor.md) | E18 | Closed |
| [F18.6 — `commands` is a package, one module per command](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.6-commands-package.md) | E18 | Closed |
| [F18.7 — One owner per concept](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.7-one-owner-per-concept.md) | E18 | Closed |
| [F18.8 — Modules meet only through composition](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.8-modules-meet-through-composition.md) | E18 | Closed |
| [F18.9 — Large files split by job](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.9-large-files-split.md) | E18 | Closed |
| [F18.10 — The defects the reviews confirmed](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.10-review-defects.md) | E18 | Closed |
| [F18.11 — Checks police the repository, not kiln's output](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.11-checks-police-repository-content.md) | E18 | Closed |
| [F18.12 — The review defects release 1 takes](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.12-release-1-review-defects.md) | E18 | Closed |
| [F18.13 — Build briefs outside the record](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.13-build-briefs-outside-the-record.md) | E18 | Closed |
| [F18.14 — A kiln pin is a commit](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.14-a-pin-is-a-commit.md) | E18 | Closed |
| [F18.15 — Docs a new reader can follow](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.15-docs-a-new-reader-can-follow.md) | E18 | Closed |
| [F18.16 — A failed command leaves the repository usable](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.16-a-failed-command-leaves-the-repository-usable.md) | E18 | Closed |
| [F18.17 — CI runs the checks it implies](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.17-ci-runs-the-checks-it-implies.md) | E18 | Closed |
| [F18.18 — The board renderer is split](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.18-the-board-renderer-is-split.md) | E18 | Closed |
| [F31.1 — The archetype catalogue and its selectors](../../../specs/epics/E31-E40/E31-archetypes/F31.1-catalogue-and-selectors.md) | E31 | Closed |
| [F31.2 — A new Python repository](../../../specs/epics/E31-E40/E31-archetypes/F31.2-new-python-repository.md) | E31 | Closed |
| [F31.3 — A new web repository](../../../specs/epics/E31-E40/E31-archetypes/F31.3-web-repository.md) | E31 | Closed |
| [F31.4 — One node scaffold](../../../specs/epics/E31-E40/E31-archetypes/F31.4-one-node-scaffold.md) | E31 | Closed |
| [F31.5 — Internal packages in applications](../../../specs/epics/E31-E40/E31-archetypes/F31.5-internal-packages.md) | E31 | Closed |
| [F31.6 — Hosting an existing library workspace](../../../specs/epics/E31-E40/E31-archetypes/F31.6-hosting-a-library-workspace.md) | E31 | Closed |
| [F32.1 — The canon](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.1-the-canon.md) | E32 | Closed |
| [F32.2 — The render matrix](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.2-the-render-matrix.md) | E32 | Closed |
| [F32.3 — Committed render snapshots](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.3-render-snapshots.md) | E32 | Closed |
| [F32.4 — A suite that follows the code](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.4-a-suite-that-follows-the-code.md) | E32 | Closed |
| [F32.5 — What a new repository starts with](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.5-what-a-new-repository-starts-with.md) | E32 | Closed |
| [F33.1 — The configuration file](../../../specs/epics/E31-E40/E33-generator-core/F33.1-configuration.md) | E33 | Closed |
| [F33.2 — Modules and the composer](../../../specs/epics/E31-E40/E33-generator-core/F33.2-modules-and-composer.md) | E33 | Closed |
| [F33.3 — Templates and what they render](../../../specs/epics/E31-E40/E33-generator-core/F33.3-templates.md) | E33 | Closed |
| [F33.4 — Ownership and drift](../../../specs/epics/E31-E40/E33-generator-core/F33.4-ownership-and-drift.md) | E33 | Closed |
| [F33.5 — Recovering a failed apply](../../../specs/epics/E31-E40/E33-generator-core/F33.5-recovery.md) | E33 | Closed |
| [F33.6 — kiln generates itself](../../../specs/epics/E31-E40/E33-generator-core/F33.6-self-hosting.md) | E33 | Closed |
| [F33.7 — One definition for each shared rule](../../../specs/epics/E31-E40/E33-generator-core/F33.7-shared-definitions.md) | E33 | Closed |
| [F34.1 — The task surface](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.1-the-task-surface.md) | E34 | Closed |
| [F34.2 — Extending the task surface](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.2-extending-the-task-surface.md) | E34 | Closed |
| [F34.3 — The gate](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.3-the-gate.md) | E34 | Closed |
| [F34.4 — sync and clean](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.4-sync-and-clean.md) | E34 | Closed |
| [F34.5 — One formatter for each file type](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.5-one-formatter-for-each-file-type.md) | E34 | Closed |
| [F34.6 — A fast gate](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.6-a-fast-gate.md) | E34 | Closed |
| [F34.7 — Dev servers that run side by side](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.7-dev-server-ports.md) | E34 | Active |
| [F35.1 — One workflow and its stages](../../../specs/epics/E31-E40/E35-ci/F35.1-one-workflow-and-its-stages.md) | E35 | Closed |
| [F35.2 — The check registry and the dependency checks](../../../specs/epics/E31-E40/E35-ci/F35.2-the-check-registry-and-dependency-checks.md) | E35 | Closed |
| [F35.3 — Workflow and supply-chain security](../../../specs/epics/E31-E40/E35-ci/F35.3-workflow-and-supply-chain-security.md) | E35 | Closed |
| [F35.4 — Extending the generated CI by reference](../../../specs/epics/E31-E40/E35-ci/F35.4-extending-the-generated-ci.md) | E35 | Closed |
| [F35.5 — The kiln-devops planner](../../../specs/epics/E31-E40/E35-ci/F35.5-the-kiln-devops-planner.md) | E35 | Closed |
| [F35.6 — What a Python run selects and tests](../../../specs/epics/E31-E40/E35-ci/F35.6-what-a-python-run-selects-and-tests.md) | E35 | Closed |
| [F35.7 — Coverage and the Sonar gate](../../../specs/epics/E31-E40/E35-ci/F35.7-coverage-and-the-sonar-gate.md) | E35 | Closed |
| [F35.8 — CI for a Node library](../../../specs/epics/E31-E40/E35-ci/F35.8-node-library-ci.md) | E35 | Closed |
| [F35.9 — Publishing from CI](../../../specs/epics/E31-E40/E35-ci/F35.9-publishing-from-ci.md) | E35 | Closed |
| [F36.1 — The site configuration](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.1-site-configuration.md) | E36 | Closed |
| [F36.2 — Navigation and areas](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.2-navigation.md) | E36 | Closed |
| [F36.3 — Docs rules and checks](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.3-rules-and-checks.md) | E36 | Closed |
| [F36.4 — Package docs sites](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.4-package-sites.md) | E36 | Closed |
| [F36.5 — Work items](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.5-work-items.md) | E36 | Closed |
| [F36.6 — Derived tables](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.6-derived-regions.md) | E36 | Closed |
| [F36.7 — Instruction files](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.7-instruction-files.md) | E36 | Closed |
| [F37.1 — The check registry and the ownership boundary](../../../specs/epics/E31-E40/E37-doctor/F37.1-check-registry-and-ownership.md) | E37 | Closed |
| [F37.2 — The doctor report](../../../specs/epics/E31-E40/E37-doctor/F37.2-doctor-report.md) | E37 | Closed |
| [F37.3 — Where doctor runs](../../../specs/epics/E31-E40/E37-doctor/F37.3-where-doctor-runs.md) | E37 | Closed |
| [F37.4 — Your own content never stops an apply](../../../specs/epics/E31-E40/E37-doctor/F37.4-your-content-never-stops-an-apply.md) | E37 | Closed |
| [F38.1 — The command set](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.1-command-set.md) | E38 | Closed |
| [F38.2 — Creating a repository](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.2-creating-a-repository.md) | E38 | Closed |
| [F38.3 — Keeping a repository current](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.3-changing-a-repository.md) | E38 | Closed |
| [F38.4 — The pinned kiln](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.4-the-kiln-pin.md) | E38 | Closed |
| [F38.5 — Upgrading a repository](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.5-kiln-upgrade.md) | E38 | Closed |
| [F38.6 — kiln as an installed tool](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.6-kiln-as-a-tool.md) | E38 | Closed |
| [F38.7 — Migrations](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.7-migrations.md) | E38 | Closed |
| [F38.8 — Moving an existing repository onto kiln](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.8-moving-an-existing-repository.md) | E38 | Closed |
| [F38.9 — A generated repository works as generated](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.9-generated-repository-works.md) | E38 | Closed |
| [F38.10 — Every repository current, then no migrations](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.10-retiring-the-migrations.md) | E38 | Active |
| [F39.1 — kiln on the rn-forge libraries](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.1-kiln-on-pykit.md) | E39 | Closed |
| [F39.2 — A repository's rn-forge dependencies](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.2-repository-dependencies.md) | E39 | Closed |
| [F39.3 — One version, on the package that ships](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.3-one-version.md) | E39 | Closed |
| [F39.4 — Modules that pykit replaces are banned](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.4-replacement-bans.md) | E39 | Closed |
| [F39.5 — Import contracts](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.5-import-contracts.md) | E39 | Closed |
| [F39.6 — The architecture baseline](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.6-architecture-baseline.md) | E39 | Closed |
| [F40.1 — Versioning and changelogs](../../../specs/epics/E31-E40/E40-releases/F40.1-versioning-and-changelogs.md) | E40 | Closed |
| [F40.2 — Publishing to PyPI](../../../specs/epics/E31-E40/E40-releases/F40.2-publishing-to-pypi.md) | E40 | Closed |
| [F40.3 — Releasing a node library](../../../specs/epics/E31-E40/E40-releases/F40.3-releasing-a-node-library.md) | E40 | Closed |
| [F40.4 — The umbrella release](../../../specs/epics/E31-E40/E40-releases/F40.4-the-umbrella-release.md) | E40 | Closed |
| [F40.5 — Security evidence for a release](../../../specs/epics/E31-E40/E40-releases/F40.5-security-evidence.md) | E40 | Closed |
| [F40.6 — The releasing runbook and Dependabot](../../../specs/epics/E31-E40/E40-releases/F40.6-the-releasing-runbook.md) | E40 | Closed |
| [F41.1 — A voice and a shape for every page](../../../specs/epics/E41-E50/E41-docs-for-people/F41.1-voice-and-page-shapes.md) | E41 | Active |
| [F41.2 — Tests that check facts, not phrases](../../../specs/epics/E41-E50/E41-docs-for-people/F41.2-tests-check-facts.md) | E41 | Active |
| [F41.3 — The front door](../../../specs/epics/E41-E50/E41-docs-for-people/F41.3-front-door.md) | E41 | Active |
| [F41.4 — Architecture pages that explain](../../../specs/epics/E41-E50/E41-docs-for-people/F41.4-architecture.md) | E41 | Active |
| [F41.5 — A reference you can read as well as search](../../../specs/epics/E41-E50/E41-docs-for-people/F41.5-reference.md) | E41 | Active |
| [F41.6 — Runbooks you can follow under pressure](../../../specs/epics/E41-E50/E41-docs-for-people/F41.6-runbooks.md) | E41 | Active |
| [F41.7 — Decisions that tell their story](../../../specs/epics/E41-E50/E41-docs-for-people/F41.7-decisions.md) | E41 | Active |
| [F41.8 — Epics, features and stories people can read](../../../specs/epics/E41-E50/E41-docs-for-people/F41.8-epics-features-stories.md) | E41 | Active |
| [F41.9 — The board, the releases and the ideas](../../../specs/epics/E41-E50/E41-docs-for-people/F41.9-board-and-releases.md) | E41 | Active |
| [F41.10 — The pages kiln writes into other repositories](../../../specs/epics/E41-E50/E41-docs-for-people/F41.10-rendered-pages.md) | E41 | Active |
| [F41.11 — The final read](../../../specs/epics/E41-E50/E41-docs-for-people/F41.11-final-read.md) | E41 | New |
| [F41.12 — Other repositories can do the same](../../../specs/epics/E41-E50/E41-docs-for-people/F41.12-other-repositories.md) | E41 | New |

<!-- END derived scope -->

## Decisions

- [ADR-0010](../../../adr/ADR-0010.md) — proposed 2026-09-28, revised
  2026-11-19: the canon carries an architecture baseline, as managed records
  under `docs/adr/kiln/` (E12).
- [ADR-0001–ADR-0007](../../../adr/index.md) — 2026-09-13 to 2026-09-15: the
  decision log renumbered and consolidated.
- [ADR-0005](../../../adr/ADR-0005.md) — 2026-09-17: the web selectors are
  `--backend` and `--frontend`; the shipped cells are FastAPI and FastAPI +
  Angular.
- [ADR-0008](../../../adr/ADR-0008.md) — 2026-09-26: only published packages get
  their own docs site.
- [ADR-0009](../../../adr/ADR-0009.md) — 2026-09-26: a repository's specs are
  accepted inside that repository.
- [ADR-0003](../../../adr/ADR-0003.md) — 2026-10-01: generated regions, derived
  from the repository's inputs and never hashed.
- [ADR-0011](../../../adr/ADR-0011.md) — 2026-10-01: work is tracked as Azure
  DevOps-shaped work items.
- [ADR-0012](../../../adr/ADR-0012.md) — 2026-10-01: every repository publishes
  one MkDocs site.
- [ADR-0013](../../../adr/ADR-0013.md) — 2026-10-14: the docs site navigates by
  area tabs, and work pages open with derived summaries.
- [ADR-0014](../../../adr/ADR-0014.md) — 2026-10-14, revised 2026-10-16: a
  library workspace's CI is planned by rn-forge-devops.
- [ADR-0015](../../../adr/ADR-0015.md) — 2026-10-14: `node-lib` renders ngkit's
  CI.
- [ADR-0017](../../../adr/ADR-0017.md) — 2026-10-22, revised 2026-10-26: the CI
  planner ships inside kiln as `kiln-devops`.
- [ADR-0018](../../../adr/ADR-0018.md) — 2026-10-25, revised 2026-10-31:
  rn-forge dependencies are version ranges from PyPI.
- [ADR-0016](../../../adr/ADR-0016.md) — revised 2026-11-04: one CI standard for
  every archetype, with a check registry.

## Breaking changes

- Every repository on kiln gains kiln's architecture records under
  `docs/adr/kiln/` and the `dependencies-point-inward` contract in
  `.importlinter` at its next pin (F12.1). Code that imports upward fixes the
  import, or records an ADR that supersedes ARCH-0001.
- A FastAPI repository's `.importlinter` also gains
  `framework-stays-at-the-edge`: `domain` and `services` may not import
  FastAPI or Starlette (F12.2).
- A FastAPI `python-web-app` checks its generated API client in `task lint`;
  commit the client after `task web:client` (F5.5).
- A change only to documentation (`docs/`, `mkdocs.yml` and top-level Markdown,
  at the root or of a member) runs no package tests, smoke or scan (F25.2). A
  test that reads one of those files no longer runs on such a change: mark it
  and declare it as a `[tool.workspace-ci.suites]` suite, as kiln does with
  `docs`.

## Progress

As of 2026-12-12, every feature in scope is closed; F25.2, added that day, was
the last. pykit and ngkit have cut over and are pinned to kiln by SHA. There is
no tag (owner decision, 2026-11-19): release 1 ships when the owner lands
`feature/v1` on `main`, and repositories then follow `main`
([F7.9](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.9-repos-follow-main.md),
release 2).

On 2026-12-20 the owner added E8 (the Azure DevOps CI provider, every archetype:
F8.1–F8.5), F25.3 and F28.12 to this release. E8's features carry open questions
to settle in a later session before any is briefed.

On 2026-12-26 the owner moved E8 to [release-2](../release-2/index.md) and took
up F18.3, the last feature before `feature/v1` lands on `main`.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](3\.[1-4]|4\.[1-9]|5\.[1-35]|6\.[134]|7\.1|9\.1|11\.[1-5]|13\.[1-3]|14\.[12]|12\.[12])'
```

## Exit criteria

- E3, E4 and E5 acceptance blocks pass: the FastAPI cells are proved and
  shipped.
- F11.1–F11.5, F13.1–F13.3 and F14.1–F14.2 acceptance blocks pass.
- F6.1's acceptance block passes: a pykit-shaped repository passes its own gate
  ([ADR-0009](../../../adr/ADR-0009.md)).
- F6.3, F6.4, F6.7, F6.8 and F6.9 acceptance blocks pass: the generated CI is
  pykit's workspace pipeline, and `init` and `apply` write no starter source
  into an adopted repository.
- F7.1, F7.5 and F7.6 acceptance blocks pass, F7.6's two run checks excepted:
  they follow the cut.
- E9's `node-lib` features pass their acceptance blocks: an ngkit-shaped
  repository passes its own gate and renders ngkit's CI.
- Every open question on an in-scope feature is answered, as an ADR or as a
  rejected option recorded on the feature.
- The cutover SOP has run on pykit and then ngkit. The owner decides when
  release 1 ships.
- E15's acceptance blocks pass: every archetype runs the one stage vocabulary
  from `ci.yml`.
- F12.1, F12.2 and F5.5's acceptance holds: kiln's architecture baseline renders
  and its contracts bite, and the web app's API client is generated.
- E16's acceptance blocks pass: `init` is retired and the cutover SOP is the
  overlay ([ADR-0019](../../../adr/ADR-0019.md)).

## Shipped

Proved 2026-11-03 at `be9429e` on `feature/v1`. kiln's CI at that commit:
[run 41590472355](https://github.com/rn-forge/kiln/actions/runs/41590472355),
green with Sonar's quality gate.

Each block ran locally in a clean worktree after `task setup`. F6.1 and F6.7 ran
with pykit's `feature/release-8`, which carries the rn-forge-devops guides page.
Exit `0` for every block:

| Exit criterion | Blocks |
| -- | -- |
| E3, E4, E5 | E3, E4, E5 |
| E4's features | F4.2–F4.9, F4.11, F4.12 |
| E5's features | F5.1–F5.3 |
| F6.1, F6.3, F6.4, F6.6–F6.9 | F6.1, F6.3, F6.4, F6.6, F6.7, F6.8, F6.9 |
| F7.1, F7.4–F7.6 | F7.1, F7.4, F7.5, F7.6 |
| E9's `node-lib` features | F9.1, F9.2, F9.3 |
| F11.1–F11.5, and E11 | F11.1–F11.5, E11 |
| F13.1–F13.3 | F13.1, F13.2, F13.3 |
| F14.1–F14.2 | F14.1, F14.2 |

**Not re-run, superseded:** F3.1–F3.4 by E3's block; F4.1 by E4's block; F7.3 by
F7.5's. F4.10, F7.2 and F13.4 have no block.

**GitHub runs the shaped repositories ask for:**

- pykit-shape:
  [run 41549190853](https://github.com/rn-forge/pykit-shape/actions/runs/41549190853).
- ngkit-shape:
  [run 41564051289](https://github.com/rn-forge/ngkit-shape/actions/runs/41564051289),
  attempt 2.

**Checked after the cut:**

- On kiln's first default-branch push after the merge, the `release` job's
  `release-state` step reports the version's state.
- pykit's cutover dispatches a `testpypi` run, and its next push to `main`
  uploads to pypi.org.
