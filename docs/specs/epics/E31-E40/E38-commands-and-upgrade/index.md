# E38 — Commands, install and upgrade

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-09-16 |

Replaces: F4.5, F6.6, F7.2, F7.4, F7.7, F7.8, F7.10, F16.1, F16.3, F16.5, F16.6,
F16.7, F16.8, F16.9, F16.11, F23.1, F23.2, F23.3, F23.4, F23.5, F23.6, F23.8,
F23.10, F23.12, F23.13, F23.14, F28.2, F30.1, F30.10

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F38.1 — The command set](F38.1-command-set.md) | Closed | release-1 | 3 Closed |
| [F38.2 — Creating a repository](F38.2-creating-a-repository.md) | Closed | release-1 | 6 Closed |
| [F38.3 — Keeping a repository current](F38.3-changing-a-repository.md) | Closed | release-1 | 6 Closed |
| [F38.4 — The pinned kiln](F38.4-the-kiln-pin.md) | Closed | release-1 | 5 Closed |
| [F38.5 — Upgrading a repository](F38.5-kiln-upgrade.md) | Closed | release-1 | 3 Closed |
| [F38.6 — kiln as an installed tool](F38.6-kiln-as-a-tool.md) | Closed | release-1 | 4 Closed |
| [F38.7 — Migrations](F38.7-migrations.md) | Closed | release-1 | 3 Closed |
| [F38.8 — Moving an existing repository onto kiln](F38.8-moving-an-existing-repository.md) | Closed | release-1 | 2 Closed |
| [F38.9 — A generated repository works as generated](F38.9-generated-repository-works.md) | Closed | release-1 | 6 Closed |
| [F38.10 — Every repository current, then no migrations](F38.10-retiring-the-migrations.md) | Active | release-1 | 1 Active · 1 New |

<!-- END derived features -->

This epic covers what a person or an agent does with kiln. They create a
repository, keep its generated files current, pin the kiln it runs, move it to a
newer one, install kiln as a tool, and bring an older repository onto the
standard. The
[command set](../../../../architecture/generator.md#the-command-set) acts on the
repository it runs in, and everything about the installed tool sits under `self`
([ADR-0022](../../../../adr/ADR-0022.md)).

A repository with an earlier lineage moves onto kiln by overlaying a freshly
generated reference ([ADR-0019](../../../../adr/ADR-0019.md)). A repository
compares kiln releases by name and pins a commit
([ADR-0028](../../../../adr/ADR-0028.md)).
