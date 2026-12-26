# Release 2 — repositories on kiln's `main`

|  |  |
| -- | -- |
| **Status** | planned |

Every repository on kiln tracks its `main` (F7.9, parked as deferred). Every
feature scheduled here moved to [release-1](../release-1/index.md) on
2026-12-10. The Azure DevOps CI provider (E8) moved here from it on 2026-12-26.
The architecture baseline (E12) and the web app's generated API client (F5.5)
moved to [release-1](../release-1/index.md) on 2026-11-19. Retiring taskkit
(F6.2) was removed on 2026-11-19: taskkit is deleted, and kiln does not track
it. Package-site deploys (F11.5) moved to [release-1](../release-1/index.md) on
2026-10-18.

## Entry criteria

- [Release 1](../release-1/index.md) ships before this one does.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F8.1 — `ci.provider`, and how kiln renders Azure Pipelines](../../../specs/epics/E1-E10/E8-ado-provider/F8.1-provider-decision.md) | E8 | New |
| [F8.2 — `docs-site` on Azure DevOps](../../../specs/epics/E1-E10/E8-ado-provider/F8.2-docs-site-on-ado.md) | E8 | New |
| [F8.3 — The Python archetypes on Azure DevOps](../../../specs/epics/E1-E10/E8-ado-provider/F8.3-python-on-ado.md) | E8 | New |
| [F8.4 — `node-lib` on Azure DevOps](../../../specs/epics/E1-E10/E8-ado-provider/F8.4-node-lib-on-ado.md) | E8 | New |
| [F8.5 — Dependency updates and pipeline lint on Azure DevOps](../../../specs/epics/E1-E10/E8-ado-provider/F8.5-maintenance-on-ado.md) | E8 | New |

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
git log --format='%h %ad %s' --date=short -E --grep='[FS](7\.9|8\.[1-5])'
```

## Exit criteria

- F7.9's acceptance holds: every repository on kiln tracks `main`.
- E8's features are closed: every archetype renders Azure Pipelines when
  `[ci] provider` is `ado`.

intellibuild is not in this release; it is built on its own schedule from the
intellibuild plan once this release has shipped.

## Shipped

Filled at the cut: the kiln commit each exit criterion was proved at, and the
kiln and Nx refs the release records.
