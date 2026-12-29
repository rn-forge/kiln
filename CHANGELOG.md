# Changelog

## [Unreleased]

- `.rn-forge/kiln/standard.md` can be read by someone who has never heard of
  kiln: it opens with what kiln does for the repository, says how to fix each
  failed check, and describes only that kind of repository. Its sections from
  CI on are renumbered, and `AGENTS.md` keeps its rules in clearer words. You
  need do nothing beyond the next `task kiln:upgrade`.
- The docs rules (`_structure.md`) ask for pages a newcomer can read. They carry
  a short guide to how a page should sound and a shape for each kind of page.
  An epic, feature, release or story opens by saying what it is for, a closed
  feature keeps its explanation, and a decision opens with `## Context`. Pages
  in the old shape still pass the checks.
- An unpinned action, a direct tool call in a workflow or bad metadata on a work
  page no longer makes `kiln apply` fail and undo its changes; `kiln doctor`
  and `task validate` still report it.
- `[docs] port` (default 8080) sets the port `task docs:serve` listens on, so
  two repositories' docs sites can be served at once.
- A new repository's README, docs home, development guide and other starter
  pages say what each page is for, what to write there first and what that
  could look like. Existing repositories keep their own pages and have nothing
  to do. Only kiln's block in `docs/adr/index.md`, which now explains what
  kiln's architecture records are, changes with the next upgrade.
- `python-web-api` and `python-web-app` take `[archetype] api_port` (default
  8000), and `python-web-app` takes `web_port` (default 4200), so two
  generated apps can run at once.
- `web:dev` now passes `--port`, so a `port` in `project.json` has no effect.
- `[tasks.command_overrides]` takes `api:dev` and `web:dev`. An override
  replaces the whole command, so an overridden `web:dev` must set `API_PORT`
  for the proxy.
- The seeded Angular proxy is `proxy.conf.mjs`. An existing repository that
  changes `api_port` must replace `proxy.conf.json` with a `proxy.conf.mjs`
  that reads `API_PORT`, and point `proxyConfig` in `project.json` at it.
- An epic, feature or release page may open with an introduction above its
  metadata table.
- A failed `kiln upgrade` lists the files its gate left changed, tracked and
  untracked apart, and prints the `git restore` command for the tracked ones.
  Ctrl-C during the gate now restores the previous pin, files and locks, also
  with `--force`.
- `kiln apply --dry-run` no longer crashes on a link to a parent directory, and
  no longer reports a relink for a linked page.
- `kiln configure` and `kiln generate package` refuse to run when the config
  pins another kiln, as `kiln apply` does.
- The rendered drift runbook and development guide give the commands that work:
  `task kiln:apply`, with `--force <path>` for an edited file. kiln's own
  pages gain an upgrade runbook.
- The standard kiln renders (`.rn-forge/kiln/standard.md`) now says what kiln
  does: owned files, quality checks, importable packages, dependency rules and
  releases.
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
- The runbooks kiln writes say when to use each one, what you should see after a
  command and what to do if you see something else, and `releasing.md` treats
  a failed release job by job. The architecture records open with the problem
  and show code that follows each one and code that does not.
