# Refresh the settings kiln writes once

[Back to the ideas](index.md)

kiln keeps some files up to date and only starts others. `pyproject.toml` is one
that `kiln new` starts and then hands over. So when kiln improves what it writes
there, only new repositories gain. For example, a new Python repository runs its
tests on every core
([S34.6.2](../epics/E31-E40/E34-tasks-and-formatting/F34.6-a-fast-gate.md#s3462-a-new-python-repository-runs-its-tests-on-every-core)),
but an older one does so only if someone adds `-n auto` and `pytest-xdist` by
hand.

With this idea, a flag on `kiln apply`, perhaps `--refresh-seeded`, would write
kiln's current settings over the repository's. kiln would warn about each file
it changed, and you would review the diff in git and keep or restore each
change. Without the flag, `kiln apply` and `kiln upgrade` would leave these
files alone, as they do today. kiln would refuse to overwrite a file with
uncommitted changes, because git could not bring those back.

## What has to be settled first

Overwriting a whole file is safe only when the repository adds nothing of its
own to it. Many of these files grow: libraries, packages and scripts are added
to `pyproject.toml` and `package.json` as a matter of course, and a refresh must
not remove them. So each file needs its own rule.

| Files | What makes them hard |
| -- | -- |
| `.taplo.toml`, `.mdformat.toml`, `.yamlfmt.yaml` | Probably nothing: they hold only tool settings, so kiln could overwrite them whole. |
| `pyproject.toml` | It mixes kiln's tool settings with the repository's dependencies, scripts and workspace members. |
| `package.json`, `nx.json`, `pnpm-workspace.yaml`, `eslint.config.mjs` | They mix in the same way, and Nx's generator wrote most of them, so kiln has no template to compare with. |
| README, docs pages, task files, starter code | kiln's version is only a start, so a refresh would wipe the repository's work. They should stay out. |

These questions are open:

- Which keys in each mixed file are kiln's to refresh, and which are never
  touched?
- What happens to one setting that holds both? pykit's pytest `addopts` has
  kiln's options and two plugins of its own, and overwriting it drops the
  plugins.
- How are settings that need each other kept together? `-n auto` fails without
  `pytest-xdist`.
- Does a refresh add a missing dev tool, and does it leave the version of one
  that is already there?

The code that `kiln new` uses on `pyproject.toml` cannot be run again as it is.
It replaces every entry in `[project.scripts]`, and it adds kiln's dev tools
without looking for ones already listed.

[ADR-0003](../../adr/ADR-0003.md) says that kiln never enforces a file it only
starts. It would need a revision to allow overwriting one on request.

## Considered and rejected

- **Update a setting only while it still has the value kiln wrote.** kiln would
  have to record each value, and carry the old ones for repositories made
  before the record. Git already shows what a refresh changed.
