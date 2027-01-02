# E35 — CI

CI is what GitHub runs on every change to a repository: it checks the change
before you merge it, and publishes the release and the docs afterwards. If each
kind of repository had a pipeline of its own, a fix to one would never reach the
others, and you would have to learn each of them separately.

So kiln generates the CI, and checks that nobody has edited what it generated.
Every *archetype* (kind of repository) follows one contract: the same triggers,
the same order of stages, one barrier that every check must pass before a
release, and one required check. What differs is the work under each `task`
command ([ADR-0016](../../../../adr/ADR-0016.md)). A stage with nothing to do is
left out: a docs site has no code to test, and a Node library needs no plan of
its own, because its build tool, Nx, already works out what a change affects.

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-09-16 |

Replaces: F4.11, F6.3, F6.4, F6.7, F6.8, F6.10, F9.1, F9.3, F9.4, F9.6, F9.11,
F15.1, F15.2, F15.3, F15.4, F15.6, F15.7, F15.8, F15.9, F15.10, F25.1, F25.2,
F25.3, F30.4, F30.11, F30.13, F30.14

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F35.1 — One workflow and its stages](F35.1-one-workflow-and-its-stages.md) | Closed | release-1 | 5 Closed |
| [F35.2 — The check registry and the dependency checks](F35.2-the-check-registry-and-dependency-checks.md) | Closed | release-1 | 4 Closed |
| [F35.3 — Workflow and supply-chain security](F35.3-workflow-and-supply-chain-security.md) | Closed | release-1 | 5 Closed |
| [F35.4 — Extending the generated CI by reference](F35.4-extending-the-generated-ci.md) | Closed | release-1 | 4 Closed |
| [F35.5 — The kiln-devops planner](F35.5-the-kiln-devops-planner.md) | Closed | release-1 | 4 Closed |
| [F35.6 — What a Python run selects and tests](F35.6-what-a-python-run-selects-and-tests.md) | Closed | release-1 | 5 Closed |
| [F35.7 — Coverage and the Sonar gate](F35.7-coverage-and-the-sonar-gate.md) | Closed | release-1 | 4 Closed |
| [F35.8 — CI for a Node library](F35.8-node-library-ci.md) | Closed | release-1 | 7 Closed |
| [F35.9 — Publishing from CI](F35.9-publishing-from-ci.md) | Closed | release-1 | 5 Closed |
| [F35.10 — CI runs every check it claims](F35.10-ci-runs-every-check-it-claims.md) | Active | release-1 | 5 Closed |
| [F35.11 — Coverage with parallel tests](F35.11-coverage-with-parallel-tests.md) | Closed | release-1 | 1 Closed |
| [F35.12 — A job of your own can wait for kiln's checks](F35.12-a-declared-job-waits-for-other-checks.md) | Closed | release-1 | 1 Closed |
| [F35.13 — One Python version, and you can move ahead of kiln](F35.13-one-python-version.md) | Active | release-1 | 1 New · 1 Closed |

<!-- END derived features -->

The features fall into three groups:

- **The shared shape.** [F35.1](F35.1-one-workflow-and-its-stages.md) is the
  workflow and its stages.
  [F35.2](F35.2-the-check-registry-and-dependency-checks.md) lists the checks
  in one place and adds the ones on dependencies.
  [F35.3](F35.3-workflow-and-supply-chain-security.md) secures the workflows
  themselves, and [F35.4](F35.4-extending-the-generated-ci.md) is how you add
  to them. [F35.12](F35.12-a-declared-job-waits-for-other-checks.md) lets a
  job you add wait for all of kiln's checks.
  [F35.13](F35.13-one-python-version.md) lets the repository choose the Python
  version that CI runs on.
- **What runs in it.** [F35.5](F35.5-the-kiln-devops-planner.md) is the
  *planner*, the program behind the CI tasks.
  [F35.6](F35.6-what-a-python-run-selects-and-tests.md) and
  [F35.8](F35.8-node-library-ci.md) cover the tests of a Python repository and
  of a Node library, and [F35.7](F35.7-coverage-and-the-sonar-gate.md) covers
  the Sonar scan. [F35.11](F35.11-coverage-with-parallel-tests.md) repairs the
  coverage of tests that run in parallel.
- **What comes out.** [F35.9](F35.9-publishing-from-ci.md) publishes a release.

[F35.10](F35.10-ci-runs-every-check-it-claims.md) is still to be built. It adds
checks that CI leaves out today: the dependency audit and licence check of a
Node library, and the frontend tests of a web app.

You commit the generated workflows, and CI only runs them. It never changes a
generated file, and it uses the kiln at the commit your repository *pins* (names
in its configuration), so a new kiln changes nothing until you move that pin
([ADR-0006](../../../../adr/ADR-0006.md)). Logic that is more than calling a
`task` does not go into a workflow. It lives in the planner, `kiln-devops`
([ADR-0017](../../../../adr/ADR-0017.md)).

[CI](../../../../architecture/ci.md) explains how the stages, checks and
extension points work today. This epic records what was promised in each part
and why.
