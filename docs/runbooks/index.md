# Runbooks

A runbook is for a job you do rarely, or for the moment something has gone
wrong. Find your situation below. Each page says when to use it and what you
will have at the end.

**You want to set up or change a repository**

| Your situation | Runbook |
| -- | -- |
| You are starting a new repository | [Creating a repository](creating-a-repo.md) |
| A repository has a history of its own and should move onto kiln | [Cutting a repository over to kiln](cutover.md) |
| A repository kiln generated should use a newer kiln | [Upgrading a repository](upgrading-a-repo.md) |

**A check or an upgrade failed**

| Your situation | Runbook |
| -- | -- |
| A generated file was edited or deleted, and `task lint` says it `has drifted` or `is missing` | [Recovering from drift](recovering-from-drift.md) |
| `config.toml` was edited, and CI says a file `would be update by a fresh render` | [Recovering from drift, step 3](recovering-from-drift.md#3-if-the-drift-is-config-not-content) |
| `task kiln:upgrade` stopped with an error | [Upgrading a repository, when it fails](upgrading-a-repo.md#when-it-fails) |

**You are releasing a version**

kiln also writes the releasing page into each repository, fitted to its
archetype. Outside kiln's own repository, read your copy in
`docs/runbooks/releasing.md`.

| Your situation | Runbook |
| -- | -- |
| You want to cut a release, or a release failed | [Releasing](releasing.md) |
| You are releasing kiln itself, and the release removes a migration, a step that brings older repositories up to date | [Releasing, this repository's steps](releasing-repo.md) |
