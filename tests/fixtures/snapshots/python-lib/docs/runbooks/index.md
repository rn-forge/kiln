# Runbooks

A runbook is for a job you do rarely, or for the moment something has gone
wrong. Find your situation below. Each page says when to use it and what you
will have at the end.

| Your situation | Runbook |
| -- | -- |
| You want to add a package to this repository | [Adding A Package](adding-a-package.md) |
| A generated file was edited or deleted, and `task lint` says it `has drifted` or `is missing` | [Recovering From Drift](recovering-from-drift.md) |
| `.rn-forge/kiln/config.toml` was edited, and CI says a file `would be update by a fresh render` | [Recovering From Drift, step 3](recovering-from-drift.md#3-if-the-drift-is-config-not-content) |
| You want to cut a release, or a release failed | [Releasing](releasing.md) |
| You are about to release, and want the steps that only this repository has | [Releasing, this repository's steps](releasing-repo.md) |
