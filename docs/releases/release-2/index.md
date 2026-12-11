# Release 2 — repositories on kiln's `main`

|  |  |
| -- | -- |
| **Status** | planned |

Every repository on kiln tracks its `main` (F7.9). The architecture baseline
(E12) and the web app's generated API client (F5.5) moved to
[release-1](../release-1/index.md) on 2026-11-19. Retiring taskkit (F6.2) was
removed on 2026-11-19: taskkit is deleted, and kiln does not track it.
Package-site deploys (F11.5) moved to [release-1](../release-1/index.md) on
2026-10-18.

## Entry criteria

- [Release 1](../release-1/index.md) ships before this one does.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F5.6 — The FastAPI–Angular starter uses a typed page and the generated client](../../specs/epics/E5-web-archetypes/F5.6-starter-typed-page-and-client.md) | E5 | Closed |
| [F6.2 — Retire taskkit](../../specs/epics/E6-rebuild-the-repos/F6.2-retire-taskkit.md) | E6 | Removed |
| [F7.10 — An installed kiln, and every `python-tool`, completes on `<TAB>`](../../specs/epics/E7-pykit-release-pin-flip/F7.10-shell-completion.md) | E7 | Closed |
| [F9.11 — The consumer runner resolves workspace peers to the current build](../../specs/epics/E9-node-archetypes/F9.11-consumer-resolves-workspace-peers.md) | E9 | Closed |
| [F18.10 — The defects the reviews confirmed](../../specs/epics/E18-kiln-simplification/F18.10-review-defects.md) | E18 | Closed |
| [F18.11 — Checks police the repository, not kiln's output](../../specs/epics/E18-kiln-simplification/F18.11-checks-police-repository-content.md) | E18 | Closed |
| [F23.5 — `kiln apply` asks what to overwrite](../../specs/epics/E23-command-surface/F23.5-apply-asks-what-to-overwrite.md) | E23 | New |
| [F23.6 — `kiln new` asks with menus](../../specs/epics/E23-command-surface/F23.6-new-asks-with-menus.md) | E23 | New |
| [F23.7 — Doctor's JSON carries every finding field](../../specs/epics/E23-command-surface/F23.7-doctor-json-carries-every-finding-field.md) | E23 | Closed |
| [F23.8 — kiln's CLI takes root and subcommand options through the command context](../../specs/epics/E23-command-surface/F23.8-options-through-the-command-context.md) | E23 | Closed |
| [F23.10 — `kiln apply` refreshes config.toml's comments](../../specs/epics/E23-command-surface/F23.10-apply-refreshes-config-comments.md) | E23 | Closed |
| [F23.12 — `kiln apply` drops a removed key's provenance](../../specs/epics/E23-command-surface/F23.12-apply-prunes-removed-config-keys.md) | E23 | Closed |
| [F24.1 — `task version` bumps a Python package](../../specs/epics/E24-releasing-runbook/F24.1-version-bumps-in-python.md) | E24 | Closed |
| [F24.2 — The managed releasing runbook and its seeded companion](../../specs/epics/E24-releasing-runbook/F24.2-the-releasing-runbook.md) | E24 | Closed |
| [F24.4 — `task version` writes the heading doctor checks](../../specs/epics/E24-releasing-runbook/F24.4-task-version-writes-the-heading-doctor-checks.md) | E24 | Closed |
| [F24.5 — The runbook says how a release absorbs Dependabot updates](../../specs/epics/E24-releasing-runbook/F24.5-the-runbook-absorbs-dependabot-updates.md) | E24 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Progress

As of 2026-11-19, F7.9 waits on release 1, and F18.10 and F18.11 are new. On
2026-11-21 the owner parked F7.9 (deferred, no Iteration).

F18.10 and F18.11 closed on 2026-11-24.

On 2026-12-07, F23.5's S23.5.1 and F23.6 wait on pykit's Release 17
(`rn-forge-commons` 0.10.7 and 0.10.8, `rn-forge-tooling` 0.5.2). S23.5.2 does
not wait.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](7\.9)'
```

## Exit criteria

- F7.9's acceptance holds: every repository on kiln tracks `main`.

intellibuild is not in this release; it is built on its own schedule from the
intellibuild plan once this release has shipped.

## Shipped

Filled at the cut: the kiln commit each exit criterion was proved at, and the
kiln and Nx refs the release records.
