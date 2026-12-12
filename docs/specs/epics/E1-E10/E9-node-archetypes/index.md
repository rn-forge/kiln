# E9 — The node archetypes

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-10-29 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F9.1 — `node-lib` renders ngkit's CI](F9.1-node-lib-hosts-ngkit-ci.md) | Closed | release-1 | 15 Closed |
| [F9.2 — One node scaffold](F9.2-one-node-scaffold.md) | Closed | release-1 | 10 Closed |
| [F9.3 — Node CI holds for ngkit and for every `node-lib`](F9.3-node-ci-holds-for-every-node-lib.md) | Closed | release-1 | 8 Closed |
| [F9.4 — The node CI helpers run from `kiln-devops`](F9.4-node-helpers-in-kiln-devops.md) | Closed | release-1 | 6 Closed |
| [F9.5 — What ngkit's cutover found about node-lib releases](F9.5-node-lib-release-findings.md) | Closed | release-1 | 6 Closed |
| [F9.6 — Nx Cloud agents can run `task`](F9.6-nx-cloud-agents-run-task.md) | Closed | release-1 | 1 Closed |
| [F9.7 — `node-lib` changelogs come from written notes, not commits](F9.7-node-lib-changelog-from-written-notes.md) | Closed | release-1 | 2 Closed |
| [F9.8 — Frontend tests pass on Node 25 and later](F9.8-node-tests-on-newer-node.md) | Closed | release-1 | 1 Closed |
| [F9.9 — Only a web app's standard names ngkit tarballs](F9.9-ngkit-tarballs-only-in-web-apps.md) | Closed | release-1 | 1 Closed |
| [F9.10 — A web app takes ngkit 0.8.0 from npm](F9.10-ngkit-from-npm.md) | Closed | release-1 | 1 Closed |
| [F9.11 — The consumer runner resolves workspace peers to the current build](F9.11-consumer-resolves-workspace-peers.md) | Closed | release-1 | 2 Closed |
| [F9.12 — `kiln upgrade` floors `@rn-forge/ng-bootstrap`'s Angular peers](F9.12-ng-bootstrap-peer-floors.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

## Scope

`node-lib` (pnpm/Nx workspace of published UI libraries; prior art ngkit;
release tag `v<version>` for one fixed group, as ngkit does —
[ADR-0015](../../../../adr/ADR-0015.md)) and `node-web-app` (standalone
pnpm-managed Nx frontend consuming remote APIs; release tag `v<version>`). Both
are named in the catalogue ([ADR-0005](../../../../adr/ADR-0005.md)) so the
taxonomy is fixed. `node-lib` is release-1, so that ngkit can adopt kiln.
`node-web-app` stays deferred, because nothing in scope uses it.

Frontend support here builds on E5's shared frontend module
([S5.2.4](../E5-web-archetypes/F5.2-kiln-new-web-end-to-end.md#s524-frontend-scaffolding-has-its-own-module));
it is not copied into the node module. Keep `--frontend` as the implementation
selector, validated against each archetype; the archetype selects the toolchain
and component topology ([ADR-0005](../../../../adr/ADR-0005.md)).

Markdown in a node archetype is formatted by mdformat under the seeded
`.mdformat.toml`, as in every other archetype, never by prettier: kiln seeds no
Prettier configuration; a repository that adds Prettier lists `*.md` in
`.prettierignore`, so the docs tree stays byte-identical across archetypes.
ngkit's configuration is the prior art.

Revised 2026-11-09 (S16.7.3): kiln renders `.prettierrc` and a fenced
`.prettierignore` block for node-lib and python-web-app; the block lists `*.md`,
so Prettier and mdformat still never format the same file.

## Decisions

**Unparked 2026-10-14.** The owner wants ngkit to adopt kiln before release-1
ships, so `node-lib` moves into release-1. `node-web-app` stays deferred: no
repository in scope uses it. The decisions are
[ADR-0015](../../../../adr/ADR-0015.md).

1. **ngkit is `node-lib`**, not hand-managed. Its template-owned and
   repository-owned split (`docs/architecture/ci-template.md`) maps onto
   kiln's generated and seeded files.
1. **mdformat runs through uv.** [ADR-0012](../../../../adr/ADR-0012.md) already
   decided this on 2026-10-01: MkDocs and mdformat are pinned and run through
   `uv` in every repository. A `node-lib` repository has a root
   `pyproject.toml` with no package, whose dev group pins the docs tooling and
   kiln.
1. **`node-lib` meets [ADR-0016](../../../../adr/ADR-0016.md)'s CI contract.**
   It may keep its Nx-native affected CI
   ([ADR-0015](../../../../adr/ADR-0015.md)) only while it does. Where ngkit's
   CI diverges is listed on
   [F9.1](F9.1-node-lib-hosts-ngkit-ci.md#audit-against-the-ci-contract).
