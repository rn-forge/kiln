# Development

This guide is for changing kiln itself. It takes you through one small, real
change, from a fresh clone to a commit that is ready for review. After that come
the commands you use every day, what the checks do and where the tests are.

kiln writes files into other repositories, such as their task files and their CI
workflows. The text of those files comes from *templates* in this repository, so
one edited line here can reach every repository that uses kiln. Most of the
steps below are there to show you that effect before anybody else meets it.

To use kiln in a repository of your own, read [Using kiln](using-kiln.md)
instead.

## Changing a template

The example fixes a real gap. kiln gives every repository an `.editorconfig`,
which tells editors to indent with spaces. `make` rejects a recipe line that is
indented with spaces, so a `Makefile` in such a repository needs its own rule.

Follow along on a branch, and throw it away at the end. The output is from a
real run. A line with `...` marks output that we left out.

### 1. Get a working copy

You need `git`, `uv` and `task`. Work in progress is on the branch `feature/v1`,
so start there:

```bash
git clone --branch feature/v1 https://github.com/rn-forge/kiln
cd kiln
git switch -c makefile-tabs
task setup
```

`task setup` installs this checkout's own kiln and every tool the checks need.
In this repository `task` runs that kiln, not a published one, so an edit to a
template takes effect the next time you run a command. It worked if it ends
without an error.

### 2. Edit the template

Templates are Jinja files whose names end in `.j2`. Each belongs to a *module*,
one concern of a repository such as its docs or its CI, and is in that module's
`templates/` folder under `src/rn_forge/kiln/modules/`. Add these lines to the
end of `src/rn_forge/kiln/modules/core/templates/editorconfig.j2`, after a blank
line:

```text
[Makefile]
indent_style = tab
```

### 3. Apply it to this repository

kiln generates this repository too, so its own `.editorconfig` is now out of
date. Let kiln write it again:

```bash
task kiln:apply
```

```text
...
.editorconfig managed update
.mdformat.toml seeded skip
...
```

Only the line that says `update` matters. kiln rewrote that file, which is
*managed*, meaning kiln owns all of it, and recorded what it wrote in
`.rn-forge/kiln/state.json`. The `skip` line is a *seeded* file: kiln writes it
once and then leaves it to the repository.

This step is easy to forget, because a plain `task lint` still passes without
it. CI makes a stricter check and would fail. Do not edit `.editorconfig`
yourself instead: kiln's record would no longer match the file, and `task lint`
would report it.

### 4. Update the snapshots and read the diff

A template does not show you what comes out of it, or where. So this repository
commits its *snapshots*: the files kiln's templates render for each *cell*, one
kind of repository with one set of options. Render them again, and look at what
changed:

```bash
task self:snapshots:update
git diff --stat -- tests/fixtures/snapshots
```

```text
 tests/fixtures/snapshots/docs-site/.editorconfig                       | 3 +++
 tests/fixtures/snapshots/node-lib/.editorconfig                        | 3 +++
...
 7 files changed, 21 insertions(+)
```

Your three lines reached all seven cells. Now read the full diff with
`git diff -- tests/fixtures/snapshots`. Each cell shows the same change:

```text
...
 [*.md]
 trim_trailing_whitespace = false
+
+[Makefile]
+indent_style = tab
```

Ask two questions of it. Is every changed line one you meant to change? And is
every cell in the list one you meant to reach? A cell you did not expect means
that the template is used more widely than you thought. The tests cannot answer
this for you: once the snapshots are updated they pass, whether the new text is
right or wrong.

### 5. Say so in the changelog

People who upgrade kiln see new lines in their files and want to know why. Add a
line under `## [Unreleased]` in `CHANGELOG.md`, written for them:

```markdown
- `.editorconfig` tells editors to indent a `Makefile` with tabs, because `make`
  rejects a recipe line indented with spaces.
```

`task lint` checks that a snapshot change comes with a new line, but it compares
your work with `main`. `feature/v1` already has many lines that `main` lacks, so
there the check passes even if you forget yours. Compare with `feature/v1`
instead:

```bash
GITHUB_BASE_REF=feature/v1 task self:lint:changelog
```

It counts work you have not committed yet, and prints no message when the line
is there. If it is missing, you get one for each changed cell:

```text
...
changelog.snapshot-unrecorded: docs-site: tests/fixtures/snapshots/docs-site/ changed since origin/feature/v1, and CHANGELOG.md has no new line under ## [Unreleased]
...
```

### 6. Run the checks

First run the lint with kiln's full check, the one CI makes:

```bash
task lint KILN_DOCTOR_FULL=1
```

`KILN_DOCTOR_FULL=1` makes kiln render its files again and compare them with
yours. This is what catches a forgotten step 3. The lint has eleven parts and
stops at the first that fails, so it passed if you see the last one and no error
after it:

```text
...
--- [11/11] self:lint:adrs
task: [self:lint:adrs] uv run python scripts/adr_length_check.py
```

Then run everything:

```bash
task validate
```

It runs the lint again, then the type check, the tests and the docs build. The
tests take several minutes. Your change is ready when the last of the four
stages, `### [4/4] docs:build`, ends with `Documentation built`.

This change needs no test of its own, because the snapshots already show the new
text. A change to what kiln *does*, such as a new check, does need one.

### 7. See it in a whole repository

A snapshot holds only the text that kiln's templates render. It cannot show that
the text works beside everything else in a repository. For that, let kiln really
create one, and run that repository's own checks. `ARCHETYPE` is the kind of
repository to create:

```bash
task self:golden:render ARCHETYPE=python-tool
task self:golden:validate ARCHETYPE=python-tool
```

```text
...
cell        | setup+validate | actionlint | docs | result
python-tool | PASS           | PASS       | PASS | PASS
```

The repository is in `.goldens/working/python-tool/`, a folder that git ignores.
Open it and read your change where its users will see it. Check it with
`self:golden:validate`, which uses the kiln in this checkout. `task validate`
run inside it would fetch the published kiln that the repository names, and that
one does not have your change yet.

Without `ARCHETYPE`, both commands take every cell, and `node-lib` and
`python-web-app` also need Node and `pnpm`. Do that when a change could break
one of them, such as an edit to a task file or a workflow. CI renders every cell
but runs the checks of only four
([the render matrix](../reference/standard-repo.md#the-render-matrix)).

### 8. Commit it for review

If your change belongs to a story in [the specs](../specs/index.md), the planned
work, stop here. There the review comes before the commit
([Building a story](../specs/index.md#building-a-story)).

Otherwise run `git status`, check that it lists only your change, and commit
those paths by name, so that nothing else slips in:

```bash
git add .editorconfig .rn-forge CHANGELOG.md src tests/fixtures/snapshots
git commit -m "Indent Makefiles with tabs"
```

The commit holds the template, this repository's own copy with kiln's record,
the snapshots and the changelog line. They belong together, because a commit
that leaves one out fails a check or hides what changed.

The owner, who decides what goes into kiln, reviews the rendered output and
approves it before a template change is done. That is the snapshot diff you read
in step 4, because it shows what each repository will get.

To send a real change, push the branch and open a pull request into
`feature/v1`. That does not start CI, which runs only for pull requests into
`main`. So your own run of the checks is the only one, unless somebody starts CI
by hand.

This was practice, so throw it away:

```bash
git switch feature/v1
git branch -D makefile-tabs
rm -rf .goldens
```

## When a check fails

`task` stops at the first failure, so read from the end of the output. The last
heading, such as `--- [6/11] kiln:doctor`, names the part that failed.

### The full lint

These are the two messages you are most likely to meet after a template change:

```text
✗ .editorconfig: [artifact.stale] would be update by a fresh render ...
```

You changed a template or the configuration, and this repository's own file is
still the old one. Run `task kiln:apply`, then commit the file and
`.rn-forge/kiln/state.json`.

```text
✗ .editorconfig: [artifact.drift] managed artifact has drifted from the committed state ...
```

Somebody edited the generated file itself, which kiln calls *drift*. Put the
edit in the template. Then run `task kiln:apply -- --force .editorconfig`.
Without `--force`, kiln asks before it overwrites the edit, or refuses when
there is no terminal to ask on.

### The snapshot test

```text
E       AssertionError: changed: python-app/.editorconfig
E         changed: python-tool/.editorconfig
...
E         run task self:snapshots:update, then review and commit the snapshot diff
...
FAILED tests/scripts/test_golden_matrix.py::test_committed_snapshots_match_a_fresh_render
```

What the templates render is no longer what is committed. Each line names a cell
and a file in it. If you meant to change them, go back to
[step 4](#4-update-the-snapshots-and-read-the-diff). If you did not touch a
template, do not update the snapshots. Something else you changed altered the
output, and this test has found it. To run it alone:

```bash
task test -- tests/scripts/test_golden_matrix.py
```

## This repo's own skeleton

kiln is a `python-tool` that generates its own skeleton: its task files, its CI
and the rest of what kiln writes. The settings are in
`.rn-forge/kiln/config.toml`, as in any repository on kiln. Change them or a
template, then run `task kiln:apply`. Never edit a generated file, because the
next apply would overwrite the edit or stop at it.

## The everyday loop

```bash
task setup       # install the project with its dev and docs tools
task sync        # install what the lock files list, after a pull
task deps:upgrade -- idna   # move one locked package, and install it
task format      # fix the formatting of Python, Markdown, TOML and YAML
task test -- tests/commands/test_apply.py   # run one test file
task validate    # every check: lint, types, tests, docs build
task docs:serve  # live docs on http://127.0.0.1:8080
```

Everything goes through `task`. Nobody, whether a person, an agent or CI, runs
`uv`, `pytest`, `ruff`, `pyright`, `mkdocs` or `kiln` directly. One set of
commands means that a check on your machine is the same check in CI
([ADR-0007](../adr/ADR-0007.md)). The `ci-entrypoint` check in `kiln doctor`,
which is part of the lint, fails if a workflow step calls one of these tools.

The
[README](https://github.com/rn-forge/kiln/blob/feature/v1/README.md#conventions)
has the conventions for code, docstrings and comments.

## The gate, in full

The *gate* is the set of checks that must pass before work moves on.
`task validate` runs it: `lint`, `typecheck`, `test` and `docs:build`, in that
order. `lint` runs, in order:

- ruff's lint and format check (`python:lint`)
- the import contracts, the rules about which package may import which
  (`python:lint:imports`)
- the Markdown, TOML and YAML format checks (`quality:lint:markdown`,
  `quality:lint:toml`, `quality:lint:yaml`)
- kiln's own checks (`kiln:doctor`)
- the security of the workflows (`ci:lint:workflows`)
- known vulnerabilities in the dependencies, and their licences
  (`python:lint:audit`, `python:lint:licenses`)
- this repository's checks on its changelog and decision records
  (`self:lint:changelog`, `self:lint:adrs`)

Some of these are easy to trip by accident:

- **A vulnerable dependency** fails `python:lint:audit`. If you list the package
  yourself, raise its lowest version in `pyproject.toml` and run `task sync`.
  If another package brings it in, run `task deps:upgrade -- <package>`.
- **`kiln:doctor`'s `generated` check** compares every managed file, one that
  kiln owns, with `.rn-forge/kiln/state.json`, the record `task kiln:apply`
  writes. With `KILN_DOCTOR_FULL=1` kiln also compares it with a fresh render.
- **`quality:lint:markdown`** runs mdformat over the files git lists: tracked
  and untracked, but not what `.gitignore` ignores. So it must run from the
  root of a git repository. A new page counts before you add it to git. To
  exempt a file that git does list, use `exclude` in `.mdformat.toml`.
- **`quality:lint:toml`** runs taplo over the same list, with `exclude` in
  `.taplo.toml`. A repository created before this check adopts it by adding
  `taplo` to its dev group, then running `task kiln:apply` and `task format`.

## Where the tests are

A test is in the folder named after the code it covers:

| Folder in `tests/` | What it tests |
| -- | -- |
| `commands/` | the `kiln` commands, such as `new`, `apply` and `upgrade` |
| `composition/` | the code that puts the modules together and applies the result |
| `modules/<name>/` | one module: what it renders and, in `checks/`, what it checks |
| `devops/` | `kiln-devops`, the program CI uses to plan and release |
| `migrations/` | the steps that bring an older repository up to date |
| `utils/` | shared helpers |
| `scripts/` | this repository's own `scripts/`, with the snapshot test |
| `suite/` | rules about the code and the tests themselves, such as how a test is named |
| the folder itself | what spans several of these, such as this repository's docs, its CI and the import contracts |

Two folders hold no tests that `task test` runs:

- `fixtures/` holds test data, with the snapshots in `fixtures/snapshots/`.
- `e2e/` holds two shell scripts you run by hand. Each builds a repository
  shaped like a real one, pykit or ngkit, from a fresh `kiln new`.

On your machine a test is skipped when a tool it needs, such as `pnpm`, is
missing. In CI the same test fails, so read the list of skipped tests before you
rely on a passing run.

## Where to go for more

- **To build a story**, start at [the specs](../specs/index.md), which show what
  is open, and follow [Building a story](../specs/index.md#building-a-story).
- **To learn why something is the way it is**, or to change a decision, use
  [the decision log](../adr/index.md).
- **To add a module, or move code between them**, read what
  [a module](../architecture/generator.md#modules) may own and import.
- **To add a check to CI**, see
  [adding a check to kiln](../architecture/ci.md#adding-a-check-to-kiln).
- **To change a page**, read [Writing docs](writing-docs.md) first, and run
  `task docs:generate` after adding one.

## Scanning a branch on SonarCloud

SonarCloud is the code analysis service that CI calls on a pull request. To see
its verdict before you open one, scan your branch from your machine with
`task sonar:local`. It exists only where `[ci] sonar` is on in
`.rn-forge/kiln/config.toml`, as it is here.

```bash
task sonar:local -- --dry-run   # print the target and both commands, run nothing
SONAR_TOKEN=... task sonar:local
```

It runs `task test:coverage`, scans the branch you have checked out, and waits
for the quality gate, SonarCloud's pass or fail.

- You need `SONAR_TOKEN` in the environment and `sonar-scanner` on your `PATH`.
  Install the scanner yourself, because kiln adds no dependency for it.
- It refuses to scan `main`.
- It takes the sources, the tests and the coverage report from
  `sonar-project.properties`, as the scan in CI does.
- It can fail even when the upload worked. SonarCloud's plan may refuse to show
  the data of any branch but `main`, and then waiting for the quality gate
  fails. The task passes the scanner's failure on.
- It uploads the files as they are on your disk, which may match no commit. So
  it is not evidence that CI would pass. Only the pull request's own run is.
