# E29 — Internal packages in the application archetypes

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-18 |
| **Closed Date** | 2026-12-18 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F29.1 — Internal packages in the web archetypes](F29.1-web-internal-packages.md) | Closed | release-1 | 5 Closed |
| [F29.2 — Internal packages in `python-app` and `python-tool`](F29.2-app-internal-packages.md) | Closed | release-1 | 5 Closed |

<!-- END derived features -->

The application archetypes (`python-app`, `python-tool`, `python-web-api` and
`python-web-app`) gain internal workspace packages: Python members under
`packages/<pkg>/`. Each ships inside the repository's one release and is never
published, versioned or documented on its own. `kiln new` writes the packages a
config lists, and `kiln generate package` adds one at a time. Every gate verb
covers them, and the generated import contract keeps each one below the package
that ships. With this, a web app can keep domain code, such as a render engine
or a compositor, out of its HTTP layer, so that a command line or another
consumer can reuse that code later without moving it.

`python-lib` is unchanged: its members are published packages with their own
docs and versions ([ADR-0008](../../../../adr/ADR-0008.md)).

## Context

The `packages` key is already in the `python-app` and `python-tool` settings,
and [the reference](../../../../reference/standard-repo.md) describes those
archetypes as "one uv package; optional internal workspace packages". It does
not work end to end. `kiln new` creates no member for the single-package layout,
`kiln generate package` refuses every archetype except `python-lib`, and the
`.importlinter` names only the root package, so import-linter never analyses a
member. The web settings have no `packages` key: their only Python member is the
API, and every `tasks/python.yml` line, the Sonar sources and the import
contract name `apps/api` alone. A member added by hand is not linted,
type-checked, tested, measured or scanned. The `rn-forge-deps` check also does
not count it as a workspace member.

[E10](../../E1-E10/E10-kiln-generators/index.md) deferred the `python-app` /
`python-tool` half until after release 1. The owner moved it here on 2026-12-18
so that all four archetypes get the feature in one design. The first adopter is
a local video-builder web app, whose first epic waits on
[F29.1](F29.1-web-internal-packages.md).
