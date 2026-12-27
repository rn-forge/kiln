# Changelog

## [Unreleased]

- The rendered drift runbook and development guide give the commands that work:
  `task kiln:apply`, with `--force <path>` for an edited file. kiln's own
  pages gain an upgrade runbook.
- The standard kiln renders (`.rn-forge/kiln/standard.md`) now says what kiln
  does: owned files, quality checks, importable packages, dependency rules and
  releases.
- The specs standard says a closed feature is cut to its record: metadata,
  scope, each story's acceptance and outcome, the acceptance block and what
  was rejected.
- `rn-forge-deps` no longer warns that a floor is behind kiln's seed
  (`deps.behind`). A floor below the minimum kiln's templates need is now an
  error (`deps.below-minimum`): raise it before `task kiln:upgrade`. Minimums:
  commons 0.8.1, cli 0.1.2, tooling 0.4.0, web 0.5.0, fastapi 0.5.6.
- A repository owns its rn-forge requirements. `kiln new` writes them once;
  `kiln upgrade` no longer rewrites rn-forge ranges, `@rn-forge/ng*`
  dependencies or their Angular peers, nor prints pykit's and ngkit's
  changelogs, and the standard names no version.
- `python-web-api` has no adopter and is `untested`: `kiln new` creates it only
  with `--allow-untested`. Existing repositories apply and upgrade as before.
- `[repository] description` sets `mkdocs.yml`'s `site_description`, in place of
  `docs.mkdocs.site_description`, which is now refused.
- The first recorded change to kiln's rendered output: every golden snapshot
  cell is new since `main`.
- `state.json` records `migrations` and `kiln_ref`, and no longer
  `kiln_version`.
- `[ci] doctor_full` defaults to `every-run`: CI runs `kiln doctor --full` on
  every run unless a repository sets `default-branch`.
- Generated headers no longer name a kiln version, so every generated file
  changes once. Pinning a release tag writes its commit as `[kiln] ref` and
  the tag as `[kiln] track`, and `kiln doctor` names the release.
- A failed `kiln apply`, a blocked or declined one included, puts back the files
  and folders its migrations changed, and no longer reverts other changes
  under `docs/`.
- The Sonar job is skipped when a job it waits on is cancelled or times out, as
  it already was when one fails.
- Every Python coverage run measures branches as well as lines, so the coverage
  figure Sonar reports usually drops a little. A repository that overrides
  `python:test:coverage` adds the flag to its own command.
- `[docs] work = false` turns the work-item model off: nothing is seeded,
  navigated or checked under `docs/specs/` or `docs/releases/`, and the pages
  already there stay as they are.
