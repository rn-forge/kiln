# E31 — Archetypes

A command-line tool, a set of published libraries and a web application need
different folders, tools and releases. If kiln had one layout for all of them,
it would fit none. If it had one for every framework and option, each would be
another copy of nearly the same thing. So kiln ships a short list of
*archetypes*. An archetype is a kind of repository, and it fixes the layout, the
toolchain, how the repository is released and what it depends on. Flags then
choose an implementation inside that shape, such as the backend framework of an
API.

This epic covers the archetypes kiln ships, those flags, what `kiln new` writes
to start each kind of repository, and the internal packages an application can
be split into.

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-15 |
| **Closed Date** | 2026-12-25 |

Replaces: F3.3, F4.9, F5.1, F5.2, F5.3, F5.5, F5.6, F6.1, F9.2, F9.8, F19.4,
F23.9, F27.1, F28.6, F29.1, F29.2, F30.7

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F31.1 — The archetype catalogue and its selectors](F31.1-catalogue-and-selectors.md) | Closed | release-1 | 6 Closed |
| [F31.2 — A new Python repository](F31.2-new-python-repository.md) | Closed | release-1 | 4 Closed |
| [F31.3 — A new web repository](F31.3-web-repository.md) | Closed | release-1 | 4 Closed |
| [F31.4 — One node scaffold](F31.4-one-node-scaffold.md) | Closed | release-1 | 4 Closed |
| [F31.5 — Internal packages in applications](F31.5-internal-packages.md) | Closed | release-1 | 4 Closed |
| [F31.6 — Hosting an existing library workspace](F31.6-hosting-a-library-workspace.md) | Closed | release-1 | 3 Closed |

<!-- END derived features -->

[F31.1](F31.1-catalogue-and-selectors.md) defines what an archetype is and what
the flags choose. The next three features are about the first day of a
repository: [F31.2](F31.2-new-python-repository.md) for Python,
[F31.3](F31.3-web-repository.md) for a web API or application, and
[F31.4](F31.4-one-node-scaffold.md) for the Node workspace that a library
repository and a web frontend share. The last two are about code split into
packages: [F31.5](F31.5-internal-packages.md) inside an application, and
[F31.6](F31.6-hosting-a-library-workspace.md) in a library repository that
existed before kiln.

[ADR-0005](../../../../adr/ADR-0005.md) decides that an archetype sets the shape
and that each flag is a separate choice within it.
[ADR-0025](../../../../adr/ADR-0025.md) decides the archetype for a repository
with no code. To see how an archetype and its flags become files today, read
[the generator page](../../../../architecture/generator.md#archetypes-and-flags).
