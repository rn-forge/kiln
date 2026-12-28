# E8 — The Azure DevOps CI provider

The `cicd` module, the part of kiln that writes a repository's CI, can write it
only for GitHub Actions. A team whose code lives in Azure DevOps, Microsoft's
counterpart to GitHub, cannot use that CI. One team has already copied kiln's
practices by hand instead of adopting kiln.

This epic would add a second CI provider. A repository would set
`[ci] provider = "ado"` in its configuration (ADO is short for Azure DevOps),
and kiln would *render* Azure Pipelines for it, which means generating the
pipeline files from its templates. It would do so for every *archetype*, the
kinds of repository kiln can create. The commands and the stages keep the names
they have on GitHub, so you would not have to learn a second CI. `github` stays
the default, and its rendered files do not change.

The work is planned for release 2, which comes after release 1. Before it can
start, it needs answers from you. The first is a real Azure DevOps project to
try the pipelines on. The [open questions](#open-questions) here affect the
whole epic, and each feature has its own.

|  |  |
| -- | -- |
| **State** | New |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F8.1 — `ci.provider`, and how kiln renders Azure Pipelines](F8.1-provider-decision.md) | New | release-2 | 2 New |
| [F8.2 — `docs-site` on Azure DevOps](F8.2-docs-site-on-ado.md) | New | release-2 | 2 New |
| [F8.3 — The Python archetypes on Azure DevOps](F8.3-python-on-ado.md) | New | release-2 | 4 New |
| [F8.4 — `node-lib` on Azure DevOps](F8.4-node-lib-on-ado.md) | New | release-2 | 3 New |
| [F8.5 — Dependency updates and pipeline lint on Azure DevOps](F8.5-maintenance-on-ado.md) | New | release-2 | 2 New |

<!-- END derived features -->

The features build on each other:

1. [F8.1](F8.1-provider-decision.md) settles how kiln lays out Azure Pipelines
   and adds the configuration key.
1. [F8.2](F8.2-docs-site-on-ado.md) does `docs-site`, a repository that holds
   only documentation, because the first adopter (a repository that uses kiln)
   is one.
1. [F8.3](F8.3-python-on-ado.md) does the Python archetypes.
1. [F8.4](F8.4-node-lib-on-ado.md) does `node-lib`, a workspace of TypeScript
   libraries.
1. [F8.5](F8.5-maintenance-on-ado.md) adds the repository maintenance that
   GitHub gives for free, such as dependency updates.

## Context

**Who needs it.** Two repositories now need Azure DevOps. One is a `docs-site`
blueprint whose work moves to an Azure DevOps organization. The other is a
front-end microsite that builds on Azure DevOps and may be hosted on the
client's own servers. Because kiln renders GitHub Actions only, the second
forked kiln's practices instead of adopting it. The owner scheduled the epic
into release 1 on 2026-12-20, for every archetype, and moved it to release 2 on
2026-12-26.

**Why kiln can take a second provider.** ADO was left out of kiln's first plan
(its decision D4, a numbering that plan used), but the generator was designed
with room for a second provider. The provider is an orthogonal capability: it
can be chosen separately from the archetype
([ADR-0005](../../../../adr/ADR-0005.md)). kiln also commits the CI it generates
to the repository ([ADR-0006](../../../../adr/ADR-0006.md)). That works on ADO
too, because the files a pipeline pulls in with `extends` or `template:` are
files in git.

**The Azure DevOps words these pages use**, for a reader who knows GitHub:

| Azure DevOps | What it is | Nearest thing on GitHub |
| -- | -- | -- |
| Organization, project | A project holds repositories, pipelines and boards. An organization holds projects. | An organization; a project has no exact match |
| Azure Repos | The git hosting | A GitHub repository |
| Azure Pipelines | The CI service. A pipeline is described in a file, usually `azure-pipelines.yml` | GitHub Actions and a workflow |
| Stage, job, step | A pipeline has stages, a stage has jobs and a job has steps | Jobs and steps; there are no stages |
| Template | A file of stages, jobs or steps that a pipeline includes | A reusable workflow or a composite action |
| Agent, pool | The machine that runs a job, and a named group of them. Microsoft hosts some, and you can host your own | A runner and a runner group |
| Branch policy | A rule a pull request must meet before it can merge | A branch protection rule |
| Azure Artifacts, feed | The package registry. A feed is one registry in it, for PyPI or npm packages | GitHub Packages |
| Pipeline artifact | A file a run keeps, to download later | A workflow artifact |
| `System.AccessToken` | The token each run gets to call ADO | `GITHUB_TOKEN` |
| Code wiki | Wiki pages shown from a folder of Markdown in a repository | No exact match |

**What is tied to GitHub today**, measured at `163e8266`, a kiln commit of
2026-12-19, and so needs an ADO form or has to be left out:

- every rendered file under `.github/`: the composite setup action, `ci.yml`,
  the reusable stage workflows, `dependabot.yml`, `scorecard.yml`;
- the `ci:*` tasks that read `$GITHUB_*` variables, write `$GITHUB_OUTPUT`, or
  call `gh`, GitHub's command line (`ci:plan`, `ci:sonar:target`, the
  release-state tasks);
- `devops/github.py`, and the GitHub API use in `devops/evidence.py` and
  `devops/umbrella.py`;
- the `.github/...` path rules in `cicd/config.py` (`ci.hooks`, `ci.jobs.uses`),
  and the `.github` scan scope of the `ci.entrypoint` check, which stops a CI
  step from running a tool without going through `task`, and of the pins
  checks, which want every action fixed to a commit;
- the action pins in `core/pins.toml`;
- GitHub Pages, and the `https://<owner>.github.io/<repo>/` site URL;
- the `**CI:** GitHub Actions` line in the rendered `AGENTS.md`.

**What carries over as it is:** the `task` commands, the names of the stages and
jobs, the `plan` logic in `devops/ci.py` that selects which packages to test,
`sonar-project.properties`, and the `ci.entrypoint` list of forbidden tools,
which already knows the keys ADO uses for a step.

## How each GitHub job maps to ADO

The owner's direction (2026-12-20) is to build what ADO can do, and to omit only
what it cannot. The table proposes what that means for each job.
[S8.1.1](F8.1-provider-decision.md) is where it is confirmed.

"Omit" means that kiln builds no ADO form of that job. For two of the three
omitted jobs, something else covers part of the ground:

- **dependency-review** is a GitHub action that looks at what a pull request
  adds. ADO has nothing like it without the paid add-on. `pip-audit` and
  `pnpm audit` would stand in. They check the locked Python dependencies and
  the production npm ones for known vulnerabilities, and kiln already runs
  them in `task lint`, except in a `docs-site` repository.
- **Build attestations** are lost. The table says what still ships.

| GitHub today | ADO | Proposal |
| -- | -- | -- |
| Workflows and the composite `setup` action | `azure-pipelines.yml` and `.azure-pipelines/` stage and step templates | Build |
| `plan`, which skips the test jobs of packages already proven green, through `gh` | The ADO REST builds and artifacts API, with `System.AccessToken` | Build an ADO adapter beside `devops/github.py` |
| gitleaks, which scans the history for secrets | The same binary | Build |
| Sonar, the code quality service, through the scan action | SonarQube Cloud binds to ADO, with pull-request decoration (it comments its result there); the scanner CLI through `task` | Build |
| Release, in the modes `tag-exists`, `pypi`, `npm`, `nx-dispatch` | A tag pushed with `System.AccessToken`; Azure Artifacts PyPI and npm feeds | Build |
| Nx Cloud agents, which share out a workspace's tests, and `nx-set-shas`, which finds the commits to compare | Nx Cloud supports ADO; base and head SHAs from a script | Build |
| Pages, which hosts the docs site | A pipeline artifact; optionally a code wiki | See F8.2 |
| Dependabot, which opens dependency updates | Renovate, a tool that does the same, as a scheduled pipeline | Build (F8.5) |
| actionlint and zizmor, which lint workflows | Both are GitHub-only; `check-jsonschema` against the Azure Pipelines schema | Build a substitute (F8.5) |
| dependency-review, which stops a pull request that adds a vulnerable dependency | `pip-audit` and `pnpm audit` on pull requests; ADO's own dependency scanning is a paid add-on | Omit |
| OSSF Scorecard, a rating of security practices | Does not support ADO | Omit |
| Build attestations (`attest`), signed statements of where a package was built | No equivalent; checksums and the SBOM, the list of what a package contains, still ship as artifacts | Omit the attestation |

## Open questions

- **Which Azure DevOps organization and project prove the pipelines?** kiln's
  own tests can show that a pipeline file is written, not that Azure DevOps
  runs it. Every feature therefore has checks that you would run yourself on a
  real project, with a SonarQube Cloud organization bound to it and an Azure
  Artifacts feed. The answer is the name of an organization and a project you
  can use for this. Each feature lists these checks as owner-run under its
  acceptance block, and until you name a project none of them can be run.
  Blocks S8.1.1, the first story of the epic.
- **Does one repository ever render both providers?** If yes, a repository could
  run on GitHub and on ADO at once, and kiln would keep two sets of CI files
  in it. If no, `provider` picks one, and switching it removes the other
  provider's files through the normal plan, kiln's list of the files it will
  write and remove. The proposal is no. Blocks F8.1's design.
- **Is GitHub Advanced Security for Azure DevOps in reach?** This is the paid
  add-on that scans an ADO repository for vulnerable dependencies and leaked
  secrets. If the client's organization has it, its scanning could replace the
  dependency-review job that the table omits. If not, that job stays omitted,
  and `pip-audit` and `pnpm audit` stand in for it. Answer before F8.5 is
  briefed, which is when its build instructions are written.
