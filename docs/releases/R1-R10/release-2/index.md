# Release 2 — Azure DevOps as a second CI provider

If your code is in Azure DevOps, kiln cannot set up your CI today, because it
writes CI for GitHub Actions only. This release would add Azure DevOps. You
would set `[ci] provider = "ado"` in your repository's configuration, and kiln
would write Azure Pipelines for it, with the same `task` commands and the same
stage names as on GitHub. A few GitHub jobs have no Azure DevOps counterpart,
and [the epic](../../../specs/epics/E1-E10/E8-ado-provider/index.md) lists them.

If you are on GitHub, you have nothing to do. `github` stays the default, and
the files kiln writes for it do not change.

None of this is built yet.

|  |  |
| -- | -- |
| **Status** | planned |

## Entry criteria

- [Release 1](../release-1/index.md) ships before this one does.

## Scope

All five features belong to one epic, E8. The first settles how kiln lays out
Azure Pipelines. The next three cover the *archetypes*, the kinds of repository
kiln makes. The last adds dependency updates and checks on the pipeline files.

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

## Breaking changes

None planned.

## Progress

Two things come before the work starts:

- Release 1 has to ship.
- The owner has to answer the
  [open questions](../../../specs/epics/E1-E10/E8-ado-provider/index.md#open-questions)
  on the epic, and those on its features. The first is which Azure DevOps
  project the pipelines can be tried on.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](7\.9|8\.[1-5])'
```

## Exit criteria

- [F7.9](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.9-repos-follow-main.md)'s
  acceptance holds: every repository on kiln tracks `main`, which means that
  it takes new versions of kiln from there. F7.9 is deferred and belongs to no
  release, so the owner still has to decide whether release 2 waits for it.
- E8's features are closed: every archetype renders Azure Pipelines when
  `[ci] provider` is `ado`.

intellibuild is not in this release; it is built on its own schedule from the
intellibuild plan once this release has shipped.

## Shipped

Filled in when the release ships: the kiln commit each exit criterion was proved
at, and the versions (refs) of kiln and of Nx, the tool that runs the frontend
workspaces, that the release records.
