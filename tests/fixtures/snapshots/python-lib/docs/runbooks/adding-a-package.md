# Adding a package

Use this page to add a package to this repository. At the end the package has
its own folder, version, changelog and docs site under `packages/<name>/`, CI
tests it, `task validate` passes and the first release is ready.

You do not create the files yourself. A package is also listed in the task
files, the CI setup, the docs navigation and the import rules, and a forgotten
one would leave it untested. So [kiln](https://github.com/rn-forge/kiln), the
tool that generated this repository, creates the package and updates them all.

## 1. Check the owner and the name

kiln puts the repository's address into the package's published links, such as
its documentation and changelog. It takes the address from `owner` and `name` in
the configuration, not from git:

```bash
grep -E '^(name|owner) ' .rn-forge/kiln/config.toml
```

The first `name` should be the repository's name on GitHub, and `owner` the user
or organisation that holds it. If one is wrong, correct it there and run
`task kiln:apply`. The links of packages that already exist do not change.

## 2. Generate the package

Start on a new branch, with your work committed, so that you can see what kiln
adds:

```bash
git switch -c <branch>
```

Find the version of kiln this repository uses:

```bash
grep '^ref' .rn-forge/kiln/config.toml
```

Then run that version, with the ref in place of `<ref>`:

```bash
uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@<ref>" \
  kiln generate package <name>
```

`<name>` is the name people will install, in lower-case words joined by hyphens,
such as `acme-dates`. If you have kiln installed, `kiln generate package <name>`
is enough.

You should see one line for each generated file, and `git status --short` should
list `packages/<name>/` as new and `.rn-forge/kiln/config.toml`,
`pyproject.toml` and `mkdocs.yml` among the changed files. If you see one of
these instead, nothing was written:

| You see | Do this |
| -- | -- |
| `generate.package-exists` | Choose another name. The folder or the package is already there |
| `generate.invalid-name` | Use lower-case letters, digits and hyphens |
| `kiln.pin-mismatch` | You ran another version of kiln. Use the command above, with the ref from the configuration |
| `Refusing to apply` | A generated file was edited. [Recover from drift](recovering-from-drift.md) first |

## 3. Fill the package's guides

kiln writes only a start. Replace the text in these two:

- `packages/<name>/README.md`, which is also the package's page where it is
  published. Its links must be absolute.
- `packages/<name>/docs/guides/usage.md`.

Add more guides under `packages/<name>/docs/guides/`, one page each, named in
lower-case words joined by hyphens. After you add a page, run
`task docs:generate`, which puts it in the navigation.

## 4. Check it

```bash
task setup
task validate
```

`task setup` installs the package and adds it to `uv.lock`. `task validate`
should end without an error. If it fails, its last lines name the check. Commit
everything, `uv.lock` included, because CI installs from it.

## 5. Prepare the first release

**Do this before you merge into `main`. Merging publishes the package for
good.** It starts at version `0.1.0`, and CI publishes any version that has no
release yet. Without release notes for that version, the `release` job fails.

Write the notes under `## [Unreleased]` in `packages/<name>/CHANGELOG.md`, then
give them the version they belong to:

```bash
task version -- 0.1.0 <name>
```

You should see `## [0.1.0]` with today's date above your notes. Commit that too.
Then open the pull request, merge it and watch the run, as in
[Releasing](releasing.md#cutting-a-release).
