# E37 — Doctor and checks

A repository can drift away from the standard it was created to follow. Someone
edits a file kiln generated, a docs link breaks, or a required dependency is
removed, and nothing looks wrong until it causes trouble. `kiln doctor` is how
you find out. It answers one question: does this repository still meet the
standard kiln *renders* it to (generates its files from templates to match)?

It runs the checks that each *module* contributes (a part of kiln responsible
for one concern, such as docs or CI), and reports everything it finds in one
place. It never changes a file. A check either guards a file or block (a fenced
part of a file) that kiln owns, or holds your own content to a rule the standard
defines. Content that no rule covers is left alone
([ADR-0003](../../../../adr/ADR-0003.md)).

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-13 |
| **Closed Date** | 2026-12-29 |

Replaces: F4.1, F4.6, F23.7, F23.11

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F37.1 — The check registry and the ownership boundary](F37.1-check-registry-and-ownership.md) | Closed | release-1 | 5 Closed |
| [F37.2 — The doctor report](F37.2-doctor-report.md) | Closed | release-1 | 4 Closed |
| [F37.3 — Where doctor runs](F37.3-where-doctor-runs.md) | Closed | release-1 | 4 Closed |
| [F37.4 — Your own content never stops an apply](F37.4-your-content-never-stops-an-apply.md) | Closed | release-1 | 1 Closed |
| [F37.5 — Two checks that miss a mistake](F37.5-checks-that-miss-mistakes.md) | Closed | release-1 | 2 Closed |

<!-- END derived features -->

[F37.1](F37.1-check-registry-and-ownership.md) decides what a check may look at,
[F37.2](F37.2-doctor-report.md) is the report you read, and
[F37.3](F37.3-where-doctor-runs.md) covers the places doctor runs.
[F37.4](F37.4-your-content-never-stops-an-apply.md) keeps a mistake in your own
content from undoing an apply. [F37.5](F37.5-checks-that-miss-mistakes.md),
still to be built, fixes two checks that miss a mistake. In a repository,
`task validate` and CI run it with the *pinned* kiln, the version the repository
names in its configuration ([ADR-0006](../../../../adr/ADR-0006.md)).

The standard says what `task validate` proves
([section 5](../../../../reference/standard-repo.md#5-what-task-validate-proves))
and what a full run, `kiln doctor --full`, adds
([section 6](../../../../reference/standard-repo.md#6-what-kiln-doctor-full-adds)).
