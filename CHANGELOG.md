# Changelog

## [Unreleased]

### You may have to act

- **CI now uses the Python version in `.python-version`.** If yours differs from
  the version CI used (3.14), CI moves to yours with this upgrade. Check the
  file, and run `task sync` if you change it.
- **Coverage now needs `pytest-cov` in every Python repository.** `kiln new` has
  always added it. If yours does not have it, add it to the `dev` group.
- **`deps` is now a namespace kiln generates.** If a `[tasks] includes` entry of
  yours uses it, give it another name.
- **A Python file in your top folder's `scripts/` can now fail `task lint`.**
  ruff checks that folder too. Run `task format`, which corrects most of it,
  and correct the rest by hand. A repository that overrides `python:lint` or
  `python:format` keeps its own command and gets no script check.
- **Tasks that call each other in a loop through `[tasks.extra_refs]` now fail**
  `task lint` and `kiln apply`. `task` could never finish them.
- **Remove an `extra_refs` entry for a command your repository does not have.**
  A `docs-site` has no `typecheck`, `test`, `test:coverage` or `version`. kiln
  used to ignore such an entry and now refuses it.
- **CI of a `python-web-app` now runs the frontend's tests**, in a job called
  `test-frontend`, so a failing one fails CI. A `[[ci.jobs]]` job of your own
  with that name has to be renamed.
- **A feature page needs the right start date.** A feature that is `Active` with
  no `Start Date`, or `New` with one, now fails `task lint`. Add the date the
  work started, or remove it.
- **A Node library's CI now runs three more checks:** the dependency audit, the
  licence check (when it is on) and Prettier's layout check. So CI can now
  fail on a known vulnerability, a denied licence or a file `task format`
  would change. To accept a vulnerability that has no fixed version, list it
  under `auditConfig.ignoreGhsas` in `pnpm-workspace.yaml`.
- **You choose which rn-forge versions you use.** kiln writes the requirements
  once, in `kiln new`. `kiln upgrade` no longer rewrites rn-forge ranges,
  `@rn-forge/ng*` dependencies or their Angular peers, and no longer prints
  the changelogs of pykit and ngkit. The standard names no version either.
  From now on, raise these versions yourself.
- **A lower limit that is too old now fails the lint**, as `deps.below-minimum`,
  because the files kiln writes would not work with it. Before you run
  `task kiln:upgrade`, raise yours to at least commons 0.8.1, cli 0.1.2,
  tooling 0.4.0, web 0.5.0 and fastapi 0.5.6. The old warning that a limit was
  behind kiln's own (`deps.behind`) is gone.
- **The docs site's description has moved.** kiln refuses
  `docs.mkdocs.site_description`. If you set it, move the text to
  `[repository] description`, which now fills `site_description` in
  `mkdocs.yml`.
- **CI fails if you change the configuration and forget to apply it.**
  `[ci] doctor_full` now defaults to `every-run`, so CI compares your
  generated files with a fresh render every time. To do that only on the
  default branch, set it to `default-branch`.
- **`port` in the frontend's `project.json` has no effect any more**, because
  `web:dev` passes `--port`. If you set one, move it to
  `[archetype] web_port`.
- **To change `api_port` in an existing web app, replace its proxy file.** The
  frontend finds the API through `proxy.conf.json`, which has the port written
  in it. Replace it with a `proxy.conf.mjs` that reads `API_PORT`, and point
  `proxyConfig` in `project.json` at that. New repositories have it already.
  If you keep port 8000, do nothing.
- **The coverage that Sonar reports usually drops a little**, because Python
  coverage now counts branches as well as lines. If you override
  `python:test:coverage`, add `--cov-branch` to your command.
- **A new `python-web-api` repository needs `--allow-untested`.** No repository
  uses that archetype yet, so kiln marks it `untested`. A repository that has
  it applies and upgrades as before.

### New

- **You can move to a newer Python without waiting for kiln.** Change
  `.python-version`, run `task sync` and push.
- **An upgrade raises a Python version that is too old.** When `.python-version`
  is older than the oldest Python kiln supports, or missing, `kiln apply` and
  `kiln upgrade` write that version and say so. An upgrade also updates
  `uv.lock` to match. `requires-python` stays as it is.
- **A job of your own can wait for all of kiln's checks.** Set
  `after_checks = true` on a `[[ci.jobs]]` entry that publishes, and it starts
  only once every check kiln generates has finished and none failed or was
  cancelled. Nothing changes without it.
- **`task validate:quick` is a faster gate for while you work.** It runs `lint`,
  `typecheck` and the tests, and leaves out the docs build and the pytest
  tests you mark `slow`. Every repository with code gets it. Run
  `task validate` before you push.
- **`task validate` skips tests that have already passed on the same code**, for
  example after you change only documentation. The suites in
  `[tool.workspace-ci.suites]` still run, so put a test that reads your
  documentation in one. `task test` always runs every test.
- **A new Node version runs the tests again.** In a new repository with Node
  projects, Nx no longer reuses results stored under another major version of
  Node. For the same in a repository you already have, add this to
  `sharedGlobals` under `namedInputs` in `nx.json`, and check that `default`
  lists `sharedGlobals`:
    ```json
    { "runtime": "node -p \"process.versions.node.split('.')[0]\"" }
    ```
- **`task kiln:doctor` runs kiln's own checks without the rest of `task lint`.**
  Add `KILN_DOCTOR_FULL=1` to also compare kiln's files with a fresh render,
  as CI does by default.
- **`task deps:upgrade -- <package>` upgrades one locked package**, including
  one that another package brings in, and then installs what the lock files
  list.
- You can run two generated apps at once. `python-web-api` and `python-web-app`
  take `[archetype] api_port` (default 8000), and `python-web-app` takes
  `web_port` (default 4200).
- You can serve two repositories' docs at once. `[docs] port` (default 8080)
  sets the port of `task docs:serve`.
- You can replace the commands of the dev servers, `api:dev` and `web:dev`, in
  `[tasks.command_overrides]`. An override replaces the whole command, so one
  for `web:dev` must set `API_PORT` for the proxy.
- You can turn off the specs and releases with `[docs] work = false`. kiln then
  creates, lists and checks nothing under `docs/specs/` or `docs/releases/`,
  and leaves pages already there as they are.
- `kiln doctor` names the kiln release you are pinned to. When you pin a release
  tag, kiln writes its commit as `[kiln] ref` and the tag as `[kiln] track`.
- You can have an agent rewrite your repository's own README, docs, decisions
  and specs for human readers. `kiln prompt --name rewrite-docs` prints the
  procedure it follows. This is optional, and it needs a repository upgraded
  to this kiln.
  [The upgrade runbook](https://github.com/rn-forge/kiln/blob/feature/v1/docs/runbooks/upgrading-a-repo.md#rewriting-your-own-docs-optional)
  gives a command that runs it without installing kiln.
- **A test run ends with its slowest tests**, ten at most and none under a
  second, in each Python repository or package that kiln creates. To have the
  list in a repository you already have, add
  `--durations=10 --durations-min=1.0` to `addopts` under
  `[tool.pytest.ini_options]`.

### Changed

- **The rules for building a story ask for `task validate:quick`**, with the
  tests the brief names, and for `task validate` once per group of stories and
  before a push. This is in `docs/specs/_structure.md`, in repositories that
  keep their specs there.
- **`kiln new` removes its working copy after a success.** It used to leave
  `.staging/<name>/` behind, and you had to delete it before you could use the
  name again. A failed run still keeps it.
- **`kiln new` keeps the program name and help of your `--config` file.** The
  `[cli] name` and `help` of a `python-app` or `python-tool` used to be
  replaced. The program now runs, and a tool installs, under that name. kiln
  refuses a `[cli] distribution`, `[cli] commands` or `[lifecycle] product`
  that differs from what it creates, with `new.config-later`, because the new
  repository does not have it yet.
- A feature's `## Acceptance` section now lists only what a person has to check.
  The rules for specs no longer ask for a shell script, because what a script
  can check is a test. A page of finished work can stay as it is.
- **The message for an edited or missing file gives a command that also works in
  a script:** `task kiln:apply -- --force <path>`. A refused apply names one
  such command for all the files.
- **`kiln new` refuses a frontend it cannot create.** `react` and `svelte` are
  refused at the start, with or without `--allow-untested`, where it used to
  fail partway. A repository that has one still applies and upgrades.
- **`kiln new` checks your `--config` file for untested values too.** A file
  that selects the `django` backend now needs `--allow-untested`.
- **In a Node library, the evidence record takes the source scan from the job
  that ran it**, `test-cloud` or `test-local`, not from `validate`, which runs
  no Nx target.
- **`kiln diff` shows what an apply would remove.** A file kiln no longer
  renders, or its block in one of your files, now appears as removed lines.
  `kiln diff` exits 1 when that is the only difference.
- **`BASE=HEAD~1 task ci:plan` works.** `BASE` also takes forms such as `HEAD~1`
  and `HEAD^`, which selected every package before.
- Every generated file changes once with this upgrade, because the header no
  longer names a kiln version. Later upgrades change only files whose content
  changes. `state.json` records `migrations` and `kiln_ref` in place of
  `kiln_version`.
- kiln now prints the code of each finding, such as `[artifact.drift]`, and
  keeps other text in square brackets in what it prints.
- A finding says whether it is an error or a warning. On a terminal it is shown
  by its mark and colour. Elsewhere, such as in a CI log, the line starts with
  `error:`, `warning:` or `info:`, so a script that reads the text output has
  to expect the prefix. `--json` is unchanged.
- `kiln new` prints a configuration you can copy, with its table names and
  without wrapped lines.
- `kiln apply` no longer fails, and undoes its work, over your own content: an
  unpinned action, a direct tool call in a workflow, or bad metadata on a work
  page. `kiln doctor` and `task validate` still report these.
- A failed, refused or declined `kiln apply` also puts back the files and
  folders its migrations changed. It leaves your other changes under `docs/`
  alone.
- `kiln upgrade` warns you, before it changes anything, not to edit the
  repository until it finishes, because a failed upgrade puts back the files
  it wrote and edits to them are lost.
- A failed `kiln upgrade` tells you what its checks left changed. It lists
  tracked and untracked files apart, and prints the `git restore` command for
  the tracked ones. Ctrl-C during the checks restores the previous pin, files
  and lock files, with `--force` too.
- `kiln configure` and `kiln generate package` refuse to run when the
  configuration pins another kiln, as `kiln apply` does.
- `kiln apply --dry-run` works in a repository that has a link to a parent
  directory, where it used to crash. It no longer reports a relink for a page
  that is already linked.
- The Sonar job is skipped when a job it waits for is cancelled or times out, as
  it was when one failed.

### Fixed

- **Coverage counts tests that run in parallel.** With `-n auto`, which
  `kiln new` writes, the coverage of a web app, a web API or a library was
  reported as 0%, and so was that of any suite or integration test.
- `kiln new` moves the finished repository into place instead of copying it,
  which is much faster for a web app. A run that fails no longer leaves files
  in the new folder.
- **`task setup` and `task sync` keep the Nx cache.** All worktrees of a
  repository share it, so running either in one worktree emptied it for the
  others and could stop an Nx command running there. If your `nx.json` does
  not have the Node version input described under New, run
  `pnpm exec nx reset` yourself after you switch to another version of Node.
- **`kiln --json upgrade` answers in JSON.** Standard output holds one JSON
  object. The checks' output, and why an upgrade failed, go to standard error.
- **`kiln new --config` no longer asks for what your file says.** On a terminal
  it asks only for what neither the file nor a flag gives, and the file may
  name the archetype.
- **A failed `task kiln:pin` leaves the pin alone.** When the apply is refused,
  fails or is interrupted, `[kiln] ref` and `track` are what they were, and so
  is the rest of `config.toml`. You get the fixed task with your next upgrade.
- **The tables of CI checks match what CI runs.** "Services, smoke, suites" is
  marked for every Python archetype, the Nx check is called "Nx lint, test,
  build" and names the frontend's tests in a `python-web-app`, and
  `internal-ranges` says that it always runs in a `node-lib`.
- **The comments in `config.toml` are true.** The one for `required` in
  `[[ci.jobs]]` says that neither `checks-ok` nor `ci-ok` waits for a job with
  `False`. While `[repository] description` is unset, its commented line shows
  the text kiln writes in `mkdocs.yml`.

### Docs that kiln writes

None of these needs anything from you beyond the upgrade.

- `releasing.md` says to add a pending trusted publisher on PyPI for a new
  package, not to create an empty project first.
- `AGENTS.md` says kiln is pinned by `[kiln] ref` only when your repository has
  a pin.
- The specs rules no longer let a story have its own file, which kiln never
  read, and they list `Security Evidence` among a release's keys.
- A `python-lib`'s `standard.md` says that at least one package must declare
  `rn-forge-commons`, which is what the check asks.
- `.rn-forge/kiln/standard.md` can be read by someone who has never heard of
  kiln. It opens with what kiln does for the repository, says how to fix each
  failed check, and describes only that kind of repository. Its sections from
  CI on have new numbers. `AGENTS.md` keeps its rules in clearer words.
- The runbooks say when to use each one, what you should see after a command,
  and what to do if you see something else. They give the commands that work,
  such as `task kiln:apply -- --force <path>` for an edited file.
  `releasing.md` treats a failed release job by job.
- The architecture records in `docs/adr/kiln/` open with the problem, and show
  code that follows each one and code that does not. kiln's block in
  `docs/adr/index.md` explains what they are.
- The docs rules (`_structure.md`) ask for pages a newcomer can read. They have
  a short guide to how a page should sound and a shape for each kind of page.
  An epic, feature, release or story opens by saying what it is for, a closed
  feature keeps its explanation, and a decision opens with `## Context`. Pages
  in the old shape still pass the checks.
- An epic, feature or release page may open with an introduction above its
  metadata table.
- A new repository's README, docs home, development guide and other starter
  pages say what each page is for, what to write there first and what that
  could look like. Existing repositories keep their own pages.
- The releasing runbook takes in each Dependabot update as one commit, with
  `git merge --squash`, where it used a merge commit. The fix an update needs
  goes into the same commit.
