# Creating a repository

Use this page when you are starting a new repository. To move an existing one
onto kiln and keep its history, see [cutting a repository over](cutover.md).

At the end you have a repository that passes its own checks, with your first
commit in it, ready to push. `kiln new` does the mechanical part. Three
decisions are yours: which archetype (the kind of repository) to use, what to
add that belongs only to this repository, and what to do when nothing fits.

You need `uv`, `task` and kiln. If you have no kiln yet, see
[Get kiln](https://github.com/rn-forge/kiln/blob/feature/v1/README.md#get-kiln).
An archetype with a frontend, and `node-lib`, also needs Node and `pnpm`.

## 1. Choose the archetype

The archetype decides the layout, the tools and how releases work, and kiln does
not move your code if you change it later. Ask what the repository *ships*, not
what it contains.

| If it ships… | Archetype |
| -- | -- |
| a batch, a scheduled job or an ML pipeline behind a command line | `python-app` |
| a tool people install, that owns files and keeps local state | `python-tool` |
| several independently versioned packages | `python-lib` |
| an API service with no separate frontend package | `python-web-api` *(untested)* |
| an API service plus an Nx frontend app | `python-web-app` |
| several independently versioned UI libraries | `node-lib` |
| a documentation site with no code | `docs-site` |
| a standalone Nx frontend against remote APIs | `node-web-app` *(deferred: `kiln new` does not know it yet)* |

The web archetypes take `--backend fastapi`, and `python-web-app` also takes
`--frontend angular`.

*Untested* means that kiln has not proven the choice: no generated repository
checks that flag value, or no real repository uses that archetype. `kiln new`
refuses an untested choice unless you pass `--allow-untested`, whether a flag or
your `--config` file makes it. The `django` backend is untested and comes with
no starter code.

Some cases are less clear:

- **`python-app` or `python-tool`?** Ask whether it owns files outside its own
  directory. A batch that reads a database and writes a report is
  `python-app`. Anything that installs itself, or keeps local state, plugins
  or files under `$RNF_HOME` (the folder rn-forge tools share on your machine,
  normally `~/.rn-forge`), is `python-tool`. Of the two, only `python-tool`
  takes `rn-forge-tooling`, the library for programs that install themselves.
- **A service with a small built-in admin page**, such as Django admin or a
  health and status (actuator) page, is still `python-web-api`.
  `python-web-app` is for a separate frontend package that is built on its
  own.
- **Several packages that are never released separately** are a `python-app`,
  not a `python-lib`. The whole difference between the two is that a
  `python-lib` gives each package its own version and its own release tag. If
  there is one version number, there is one package as far as the standard is
  concerned. Being a monorepo decides nothing, because every archetype with
  code can hold several packages.

**If none fits, stop before you generate anything** and write a decision record
in the new repository. A new archetype or flag value is a set of templates and a
generated repository that proves them. That is real work, but it has an end and
can be reviewed. An existing archetype bent out of shape has neither.

## 2. Generate

1. **Create the repository.** `--owner` is the GitHub user or organization that
   will hold it.

    ```bash
    kiln new ../my-repo --archetype python-app --owner my-org --yes
    ```

    You should see the resolved configuration, one line for each file, and at the
    end:

    ```text
    Created ../my-repo
    cd ../my-repo
    task setup
    ```

    To look before anything is written, replace `--yes` with `--dry-run`. Without
    either, `kiln new` on a terminal asks for the values you left out of the
    command and the `--config` file, shows the preview, and writes only when
    you answer yes. With no terminal it only previews. Every question has a
    flag, so an agent can run the same command unattended.

    If it stops instead, your target directory is unchanged:

    | You see | Do this |
    | -- | -- |
    | `new.owner-required` | Pass `--owner`, or set the owner in a `--config` file |
    | `untested value(s) …` | Pass `--allow-untested` if you accept the risk. `from --config` marks a value your file sets |
    | `new.frontend-unsupported` | Choose a frontend that the message lists, in the flag or in your `--config` file. `--allow-untested` does not help |
    | `../my-repo is not empty` | Choose an empty or new directory |
    | `… already exists; staging is never reused` | An earlier run failed and left its working copy in `.staging/<name>/`, in the directory you ran kiln from. Look there for how far it got. Then delete that folder and run again |

1. **Install the environment**, in the new repository:

    ```bash
    cd ../my-repo
    task setup
    ```

    It should end without an error and leave a new `uv.lock`. If it fails, the
    last lines name the command that did. Fix that and run it again: repeating
    `task setup` is safe. With a frontend, first check that `node -v` matches
    `.nvmrc`.

1. **Make the first commit.** `kiln new` runs `git init` and commits nothing.
   Commit after `task setup`, because CI installs from the committed `uv.lock`
   and fails without one.

    ```bash
    git add -A
    git commit -m "Initial commit from kiln new"
    ```

### A library with several packages

A `python-lib` can start with its packages in place. List them in a file and
pass it with `--config`:

```toml
[repository]
owner = "my-org"

[archetype]
packages = ["packages/alpha", "packages/beta"]
```

```bash
kiln new ../my-lib --archetype python-lib --config <file> --yes
```

kiln generates each package in order, as `kiln generate package` does. If any of
them fails, it creates no directory at all. Add `modules` to `[archetype]` when
a package's import name differs from its directory's.

### A node-lib's libraries

A `node-lib` starts with no library. The repository's own Nx generator makes
each one, not kiln. From the root of the repository, after its first commit:

```bash
pnpm exec nx g @nx/angular:library libs/<n> --name=<n> --prefix=<prefix> \
  --publishable --importPath=@<scope>/<n> \
  --unitTestRunner=vitest-angular --linter=eslint --interactive=false
```

It should end with `View Details of <n>`. Then remove one unused dependency:

```bash
pnpm exec nx lint <n> --fix
```

Nx's template declares `@angular/common`, which the new library does not use.
Until the fix removes that line from `libs/<n>/package.json`, `task validate`
fails at `node:lint` with
`The "@angular/common" package is not used by "<n>" project`, from the rule
`@nx/dependency-checks`. Do not add `ignoredDependencies` or switch the rule
off, because either would hide a dependency that really is unused. If the
library imports `@angular/common` later, the same rule reports it missing and
`--fix` adds it back.

Run `task validate`. When it passes, commit the library.

### When the pinned kiln cannot be fetched

kiln is not a dependency of the new repository. `[kiln] ref` in
`.rn-forge/kiln/config.toml` pins the version, and `task` fetches and runs it
with `uvx`. While kiln is not yet released, that commit may not be one you can
fetch. Then either set `[kiln] ref` by hand to one that you can, or run a local
checkout of kiln against the repository:

```bash
uv run --project ../kiln kiln <command>
```

After changing `ref`, run `task kiln:apply` and then `task validate`. A local
checkout helps you develop, but it does not show that the repository works for
anyone else, so go back to a ref that others can fetch before you share it.

### What `kiln new` runs

`kiln new` first lets other tools write their own starting files: `uv init`, and
for `python-web-app` and `node-lib` also `create-nx-workspace` and `nx g`. kiln
keeps no templates for those files. It adapts them, then writes its own in
[the apply sequence](../architecture/workspace.md#apply-sequence).

## 3. Wire in what is genuinely this repo's

Everything that belongs only to this repository attaches through
`.rn-forge/kiln/config.toml`. Do not edit a generated file instead: kiln owns
those, and `task lint` fails on an edit. Keep notes elsewhere too, because kiln
rewrites the comments in `config.toml`.

**To add tasks of your own**, name a task file for them. In the existing
`[tasks]` table:

```toml
[tasks]
includes = [{ namespace = "self", taskfile = "tasks/self.yml" }]
```

Run `task kiln:apply`. You should see `tasks/self.yml seeded create`. *Seeded*
means that kiln wrote a starting file because there was none, and from then on
it is yours.

**To run one of them inside a root command** such as `task lint`, define the
task in `tasks/self.yml` first, here `check:brand`. Then name it:

```toml
[tasks.extra_refs]
lint = ["self:check:brand"]
```

Run `task kiln:apply` again, then `task lint`. Your task should be its last
step. If the apply says that `tasks.extra_refs.lint` calls a task that
`tasks/self.yml` does not define, kiln has changed no generated file. Define the
task and apply again.

**To replace a generated command**, and only when its shell line is wrong for
this repository:

```toml
[tasks.command_overrides]
"python:test" = "uv run pytest -q -p no:randomly"
```

Your line replaces all of kiln's. End it with `{{.CLI_ARGS}}` if you still want
to pass arguments, as in `task test -- <path>`. Run `task kiln:apply`, then the
command you replaced, here `task test`.

Overriding `python:test` also changes how CI measures coverage. Normally each
test job measures it, but kiln cannot know what your command measures. So the
Sonar job runs the tests again for coverage, and with Sonar off, CI measures
none.

If the new repository replaces an older one, carry its specs and decisions over
now. This prints instructions for that. The `<ref>` is the one under `[kiln]` in
`.rn-forge/kiln/config.toml`:

```bash
uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@<ref>" \
  kiln prompt --name port-docs
```

Commit the configuration together with the files `task kiln:apply` changed.

## 4. Check it

```bash
task validate
```

This is the check CI runs: lint, then types and tests where the archetype has
code, then the docs build. It should end with `Documentation built in …` and no
error. If a step fails, the last lines name the task that failed. Fix what it
reports and run it again.

CI also asks whether kiln would write anything different from what you
committed. Ask the same question here:

```bash
task kiln:doctor KILN_DOCTOR_FULL=1
```

It should pass. If it says that a file `would be update by a fresh render`, the
configuration changed after the last apply: run `task kiln:apply` and commit.

Last, clone the repository into an empty directory and run `task setup` and
`task validate` there. They must pass. This shows that you committed everything
the repository needs. It must also work where kiln is not installed, because
`task` fetches the pinned kiln itself. Your machine has kiln, so the first CI
run is the proof of that.

## 5. Before the first push

The first push to `main` already deploys the docs and can publish a release, so
prepare GitHub first.

1. **Create an empty repository on GitHub** under the owner you gave. Do not let
   GitHub add a README, a license or a `.gitignore`, because you already have
   a first commit.

1. **Set the Pages source to GitHub Actions**, under **Settings > Pages > Build
   and deployment > Source**
   ([GitHub's steps](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)).
   No workflow can do this for you, and the docs deploy fails until it is
   done.

1. **Add `SONAR_TOKEN` as a repository secret**, under **Settings > Secrets and
   variables > Actions**. You generate the token in SonarQube Cloud, in your
   account's
   [access tokens](https://docs.sonarsource.com/sonarqube-cloud/managing-your-account/managing-tokens).
   Skip this if you set `[ci] sonar = false`, or for a `docs-site`, which
   has no Sonar job.

1. **Decide whether you want a release now.** On a push to `main`, CI creates a
   tag and a release for a version that has none. A new `python-app` starts at
   such a version, `0.1.0`. If you do not want that, set
   `[ci] release = "none"`, run `task kiln:apply` and commit. A `docs-site`
   never makes a release.

1. **Push.** The workflows act on `main`, so name the branch that first:

    ```bash
    git branch -M main
    git remote add origin https://github.com/<owner>/<repo>.git
    git push -u origin main
    ```

The `ci.yml` run should end with `ci-ok` passing. If the docs deploy or the
Sonar job fails, check steps 2 and 3 and rerun the failed jobs. If the release
fails, see the new repository's own `docs/runbooks/releasing.md`, which also has
the branch protection to set up.
