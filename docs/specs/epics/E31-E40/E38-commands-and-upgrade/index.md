# E38 — Commands, install and upgrade

kiln writes and checks much of a repository, but you decide when it acts: when
to create a repository, change a setting or take a newer kiln. If it were
unclear what a command touches, or if each machine ran whichever kiln happened
to be installed, those moments would be risky. You could lose work of your own,
or get different files from the same configuration.

This epic covers what a person or an agent does with kiln at each of those
moments. They create a repository, keep its generated files current, *pin* the
kiln it runs (name one exact version in its configuration), move it to a newer
one, install kiln as a tool, and bring an older repository onto the standard.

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
| [F38.11 — Messages you can act on](F38.11-messages-you-can-act-on.md) | Active | release-1 | 1 New · 5 Closed |
| [F38.12 — kiln does what your configuration says](F38.12-settings-kiln-honours.md) | Closed | release-1 | 7 Closed |
| [F38.13 — kiln uses what you already gave it](F38.13-kiln-uses-what-you-gave-it.md) | Closed | release-1 | 2 Closed |

<!-- END derived features -->

[F38.1](F38.1-command-set.md) sets the shape of the commands. The
[command set](../../../../architecture/generator.md#the-command-set) acts on the
repository it runs in, and everything about the installed tool sits under `self`
([ADR-0022](../../../../adr/ADR-0022.md)). [F38.6](F38.6-kiln-as-a-tool.md)
covers that installed tool.

The next features follow a repository through its life.
[F38.2](F38.2-creating-a-repository.md) creates it,
[F38.9](F38.9-generated-repository-works.md) makes sure it works as created, and
[F38.3](F38.3-changing-a-repository.md) keeps its files current.
[F38.4](F38.4-the-kiln-pin.md) fixes which kiln it runs, and
[F38.5](F38.5-kiln-upgrade.md) moves it to a newer one. The pin is a commit, and
kiln's releases have names, so you can compare them
([ADR-0028](../../../../adr/ADR-0028.md)).

An older repository gets here in one of two ways. One that an older kiln made is
converted by *migrations*, which [F38.7](F38.7-migrations.md) describes and
[F38.10](F38.10-retiring-the-migrations.md) retires. One with a history from
before kiln goes through a *cutover*, which lays a freshly generated reference
repository over it ([F38.8](F38.8-moving-an-existing-repository.md),
[ADR-0019](../../../../adr/ADR-0019.md)).

[F38.11](F38.11-messages-you-can-act-on.md) makes kiln's messages complete, and
[F38.12](F38.12-settings-kiln-honours.md) makes kiln follow your configuration,
or say why it cannot, and tidies up `kiln new`.
[F38.13](F38.13-kiln-uses-what-you-gave-it.md) makes `kiln new` and
`kiln upgrade` use everything you gave them.
