# Development

This guide takes you through one change to this repository, from a fresh clone
to a pull request, and then through what to do when a check fails.

You run everything through `task`, and never the tools behind it, so that you
and CI run the same checks with the same settings. This holds for people, for
agents and for CI, and `task lint` fails when a workflow step calls one of the
tools directly.

The tools are `uv`, `mkdocs`, `pnpm`, `npx`, `nx`, `ng` and `kiln`, which
generates this repository's standard files. The one exception is a job that no
`task` command does, such as adding a library with `pnpm exec nx g`: call the
tool yourself for that.

## The everyday loop

```bash
task setup       # once, after you clone: install the workspace and the docs tools
task test        # while you work: every library's tests
task format      # tidy the code and the docs, in place
task validate    # the gate: lint, typecheck, test, docs build
```

1. **Set up once.** `task setup` installs everything inside the repository. When
   you pull changes later, run `task sync` to match what the others installed.
1. **Make the change, with a test for it.** To see the docs as you write, run
   `task docs:serve` and open `http://127.0.0.1:8080`.
1. **Format.** `task format` rewrites files in place, so do it before you look
   at your own diff.
1. **Check.** `task validate` is the gate, the set of checks a change must pass.
   When it passes, it ends with `Documentation built in …`.
1. **Commit and open a pull request.** Include the lock files when they changed,
   because CI installs what they list.

## When a check fails

`task validate` stops at the first step that fails, and its last lines name it.
Fix that, then run it again: a later step may fail too. To repeat only one part,
run `task lint`, `task typecheck`, `task test` or `task docs:build`.

| The step that failed | What it checks | What to do |
| -- | -- | -- |
| `node:lint` | likely mistakes in the TypeScript code | correct the line the message names |
| `node:lint:format` | the layout of TypeScript, HTML, SCSS and JSON | `task format` |
| `quality:lint:markdown`, `quality:lint:toml`, `quality:lint:yaml` | the layout of those files | `task format` |
| `kiln:doctor` | the files kiln writes, the workflows and the docs | see the next table |
| `ci:lint:workflows` | mistakes and security risks in the CI workflows | correct the workflow the message names |
| `node:lint:audit` | known vulnerabilities in the npm packages you ship | raise the version of a package you list yourself; run `task deps:upgrade -- <package>` for one you do not. If no fixed version exists, you can accept the risk under `auditConfig.ignoreGhsas` in `pnpm-workspace.yaml`, as shown below the table. This step needs the network |
| `node:lint:licenses` | licences this repository does not accept, such as the GPL | use another package, or add this one to `licenses.ignore` under `[ci.checks]` in `.rn-forge/kiln/config.toml` |
| `node:typecheck` | the types in the TypeScript code, by building it | correct the line the message names |
| `node:test` | the TypeScript tests | correct the code or the test |
| `docs:build` | the docs site builds without a warning | correct the page or the link the message names |

To accept a vulnerable npm package that has no fixed version, add the advisory
to `pnpm-workspace.yaml`, with the reason in a comment:

```yaml
auditConfig:
  ignoreGhsas:
    # <package>, through <the package that needs it>: no fixed version yet.
    # Remove this when one is out.
    - GHSA-xxxx-xxxx-xxxx
```

`kiln:doctor` prints one line for each thing it found. These are the common
ones:

| The message says | What happened | What to do |
| -- | -- | -- |
| "has drifted from the committed state" | someone edited a file that kiln writes | see [Files that kiln writes](#files-that-kiln-writes) |
| "the derived … is stale" | a page was added or renamed, or a piece of work changed state | `task docs:generate` |
| "not reachable from mkdocs.yml nav" | no page links to this one | `task docs:generate`. If the message comes back, link it from its area's `index.md` |
| "step invokes … directly" | a workflow step calls a tool and not `task` | call the `task` command that does the job |

CI asks one more question: would kiln write anything different from what you
committed? To ask it here, run `task kiln:doctor KILN_DOCTOR_FULL=1`.

## Every command

These twelve have the same names in every repository with code that kiln
generates.

| Command | What it does |
| -- | -- |
| `task setup` | Prepares a fresh clone |
| `task sync` | Installs exactly what the lock files list, and trims the caches in the repository |
| `task validate` | Runs the gate |
| `task validate:quick` | Runs the gate without the docs build. Use it while you work |
| `task lint` | Runs every check of style, safety and the repository's own rules |
| `task format` | Formats code, Markdown, TOML and YAML, in place |
| `task typecheck` | Checks the types |
| `task test` | Runs the tests |
| `task test:coverage` | Runs the tests and records what they covered, as CI does |
| `task build` | Builds every library |
| `task version` | Prints the version of the libraries that are published |
| `task clean` | Removes everything you can regenerate, the installed environments included. It asks first, and `--yes` skips the question. Run `task setup` after it |

These are the commands for the docs and the lock files:

| Command | What it does |
| -- | -- |
| `task docs:serve` | Shows the docs on `http://127.0.0.1:8080`, and reloads them as you write |
| `task docs:build` | Builds the docs site, and fails on a broken link |
| `task docs:generate` | Rebuilds the parts of the docs that come from other pages, such as the navigation |
| `task deps:upgrade -- <package>` | Upgrades one locked package, such as one you do not list that has a known vulnerability, and installs it |

`task --list` prints every command you can run. A name you cannot run yourself,
such as `quality:lint:yaml`, is a step that belongs to one of the commands
above.

`task version` can also set a new version. [Releasing](../runbooks/releasing.md)
says when and how.

## Files that kiln writes

Some files, such as `Taskfile.yml` and the CI workflows, are the same in every
repository that kiln generates, apart from your settings. kiln writes them again
when it runs, so it keeps them to itself: `task lint` fails when one has been
edited, and names the file. Such a file says in its first line that it was
generated.

To change one, edit the settings in `.rn-forge/kiln/config.toml` and run
`task kiln:apply`. Then commit the settings together with the files that
changed. If you have already edited one by hand,
[Recovering from drift](../runbooks/recovering-from-drift.md) says how to keep
or undo the edit.

## After adding a docs page

Run `task docs:generate`, which adds the page to the navigation. Until you do,
`task lint` fails because the navigation is out of date. `docs/_structure.md`
says which folder a page belongs in, and how it should read.
