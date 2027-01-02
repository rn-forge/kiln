# Formatting

Which tool formats this file? It depends only on the type of the file:

| Type | Tool | Where it runs |
| -- | -- | -- |
| Markdown | mdformat | every archetype |
| TOML | taplo | every archetype |
| YAML | google-yamlfmt | every archetype |
| Python | ruff | the Python archetypes |
| TypeScript, HTML, SCSS, JSON | Prettier | `node-lib`, `python-web-app` |
| JSON, where Prettier does not run | none | every other archetype |

An *archetype* is a kind of repository that kiln makes, and the Python ones are
those whose names start with `python-`. In a `python-web-app`, ruff formats the
backend and Prettier the frontend. ruff looks only in `src`, `tests` and the top
folder's `scripts/`. You do not run any of these tools yourself: `task format`
fixes the files, and `task lint` checks them without changing anything.

When two tools format the same file, each undoes the other's work. When one type
is formatted differently in two archetypes, a file that kiln writes into both
cannot be clean in both. So each type has one formatter, the same wherever that
type is formatted. [ADR-0021](../adr/ADR-0021.md) records the choice, and why
JSON has no formatter where Prettier does not run.
[The standard](../reference/standard-repo.md#formatting) has the rules.

## Where each formatter lives

A task name starts with a *namespace*, the task file it comes from
([Tasks](tasks.md#files-and-namespaces)). The formatters are in two kinds of
namespace:

- **A language's own formatter stays with that language's tools.** ruff is in
  `python:`, as `python:lint` and `python:format`. Prettier is in `node:`, as
  `node:lint:format`, which runs `pnpm exec prettier --check .`, and
  `node:format`, which runs `pnpm exec prettier --write .`.
- **Every other type is in `quality:`,** because it occurs in every repository
  whatever its language. Each type has a pair of tasks, `quality:lint:<type>`
  and `quality:format:<type>`. uv installs the tools: mdformat and its plugins
  from the `docs` dependency group, and taplo and google-yamlfmt, whose
  command is `yamlfmt`, from the `dev` group.

All of these tasks are `internal: true`.

`pyproject.toml` gives each uv-installed tool a lowest version, and the lock
file fixes the exact one. A repository with no Python product still has a root
`pyproject.toml`, without a package, which is how a Node repository gets
mdformat, taplo and MkDocs.

## Lint and format agree

If the check and the fix disagreed, `task format` could leave a file that
`task lint` still rejects. So the check is always the formatter's own check
mode, run on the same files as the fix. ruff needs one more step: its linter
also edits files, so `python:format` runs `ruff check --fix` first and
`ruff format` after it, to format what the linter changed.

The `quality:lint:*` tasks are part of [the gate](tasks.md#the-gate), the checks
that must pass before a merge. `format` calls `python:format` and `node:format`,
where the archetype has them, and then every `quality:format:*` task.

## How the file list is built

A formatter should see your files and nothing else: no caches, no build output
and no installed packages. git already knows the difference, so the Markdown,
TOML and YAML tasks all ask git, through one `FILES` variable in
`tasks/quality.yml`. Each command has this shape:

```text
git grep --untracked -lz -e '' -- '<glob>' | xargs -0 -r <tool>
```

- It lists tracked and untracked files, less those that `.gitignore` ignores.
- It lists only files that are present, so a file you deleted is skipped.
- `FILES` first checks for `.git` in the current folder and fails without it.
  Otherwise git would list the files of an enclosing repository.
- The Markdown tasks pass `'*.md'`, the TOML tasks `'*.toml'`, and the YAML
  tasks both `'*.yml'` and `'*.yaml'`.

mdformat is the slowest of the three, and a repository can hold hundreds of
Markdown files. So the Markdown tasks run four processes at once, with twenty
files each time (`xargs -0 -r -n 20 -P 4`). The TOML and YAML tasks run one
process.

ruff and Prettier do not use this list. ruff formats `src` and `tests`, in each
package where there are several, and the top folder's `scripts/`. Prettier walks
the whole tree and leaves out what its ignore file names.

To replace the command of one task, set `[tasks.command_overrides]` with the
task's name, such as `quality:lint:markdown`
([Tasks](tasks.md#extending-the-surface)). The other task of the pair keeps its
own command, so override both if they are to agree.

## Ignore files and config

The style is yours to change where kiln *seeds* the file: it writes the file
once, to get you started, and leaves it to you. A *managed* file is kiln's, and
kiln writes it in full.

| File | Owner | What it holds |
| -- | -- | -- |
| `.mdformat.toml` | you, seeded | `wrap` and the plugin options |
| `.taplo.toml` | you, seeded | `include` and the 4-space style |
| `.yamlfmt.yaml` | you, seeded | a few style keys, and `exclude` |
| `.prettierrc` | kiln, managed | the Prettier options |
| `.prettierignore` | both | what Prettier must not touch |
| `.editorconfig` | kiln, managed | your editor's indent |

The two Prettier files exist only in the Node archetypes, `node-lib` and
`python-web-app`. `.editorconfig` sets an indent of 2 spaces, and 4 for TOML and
Python. The seeded `.yamlfmt.yaml` already excludes `pnpm-lock.yaml`, because a
package manager writes that file.

Prettier can also format Markdown and YAML, and it covers the whole tree, so it
would undo the work of mdformat and the YAML formatter
([ADR-0012](../adr/ADR-0012.md)). kiln therefore keeps a *block*, a fenced part
of a file that is otherwise yours, in `.prettierignore`. It lists the types
other tools own (`*.md`, `*.toml`, `*.yml`, `*.yaml`, `*.py` and `*.pyi`), the
generated and installed paths, and the paths kiln owns. The lines outside the
block are yours.

## Excluding a file, or adding a type

**To exclude a file,** add it to the config of the tool that formats it:
`exclude` in `.mdformat.toml`, `.taplo.toml` or `.yamlfmt.yaml`. For Prettier,
add a line to `.prettierignore` outside kiln's block.

**To add a type that kiln does not format,** such as JSON in a Python
repository, put a formatter in a task file of your own. Connect the file with
`[tasks] includes`, and add its tasks to `lint` and `format` with
`[tasks.extra_refs]` ([Tasks](tasks.md#extending-the-surface)).

## For people changing kiln

### How kiln's own files are proven clean

Suppose kiln wrote a workflow that its own formatter would change. You run
`task format`, the formatter edits the file, and the `generated` check in
`kiln doctor`, which compares each file with its template, reports that edit as
*drift*, a change to something kiln owns. You could not satisfy both. So the
files kiln writes are held to the same formatters as yours, and its tests prove
they are clean:

- `tests/test_formatting_clean.py` renders every archetype and runs mdformat,
  taplo and the YAML formatter in check mode over everything rendered. The
  instruction blocks in files such as `AGENTS.md` are rendered already wrapped
  the way mdformat wraps them.
- `tests/composition/test_cycle.py` checks the seeded `.mdformat.toml` and
  `.taplo.toml` with taplo.
- `tests/commands/test_new_packages.py` checks the `config.toml` and
  `pyproject.toml` that `kiln new` writes with taplo.

When one of these fails, the fix is in the template, never in a rendered file.

### Types, exclusions and versions

- **A type that every archetype needs** is a decision of the same shape as
  [ADR-0021](../adr/ADR-0021.md): one formatter, one pair of tasks, and an
  ignore line wherever another tool would touch the type.
- **A file that a package manager writes** is a problem in every repository, so
  its exclusion belongs in the config kiln seeds.
- **The lowest versions of the tools** are in `CORE_TOOLS`
  (`modules/core/tooling.py`), `CICD_TOOLS` (`modules/cicd/config.py`),
  `PYTHON_TOOLS` (`modules/python/pyproject.py`) and `docs_group`
  (`modules/docs/tooling.py`).
