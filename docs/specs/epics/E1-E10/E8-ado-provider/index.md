# E8 — The Azure DevOps CI provider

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

Adds `[ci] provider = "ado"` to the `cicd` module, so every archetype renders
Azure Pipelines instead of GitHub Actions, with the same task vocabulary and
stage vocabulary. ADO was parked from the start (D4), with the generator design
leaving room for a second provider: the provider is an orthogonal capability
([ADR-0005](../../../../adr/ADR-0005.md)), and ADO's `extends`/`template:` are
git resources, so the same committed-workflow model applies
([ADR-0006](../../../../adr/ADR-0006.md)). `github` stays the default and its
rendered files do not change.

The features run in order: the provider decision and the config key
([F8.1](F8.1-provider-decision.md)), then `docs-site`, the first adopter's
archetype ([F8.2](F8.2-docs-site-on-ado.md)), then the Python archetypes
([F8.3](F8.3-python-on-ado.md)) and `node-lib`
([F8.4](F8.4-node-lib-on-ado.md)), and last the repository-maintenance jobs
GitHub gives for free ([F8.5](F8.5-maintenance-on-ado.md)).

## Context

Two repositories now need Azure DevOps: a `docs-site` blueprint whose work moves
to an Azure DevOps organization, and a front-end microsite that builds on Azure
DevOps and may be hosted on the client's own servers. kiln renders GitHub
Actions only, so the second forked kiln's practices instead of adopting it. The
owner scheduled the epic into release 1 on 2026-12-20, for every archetype, and
moved it to release 2 on 2026-12-26.

What is provider-specific today, measured at `163e8266`:

- every rendered file under `.github/`: the composite setup action, `ci.yml`,
  the reusable stage workflows, `dependabot.yml`, `scorecard.yml`;
- the `ci:*` tasks that read `$GITHUB_*` variables, write `$GITHUB_OUTPUT`, or
  call `gh` (`ci:plan`, `ci:sonar:target`, the release-state tasks);
- `devops/github.py`, and the GitHub API use in `devops/evidence.py` and
  `devops/umbrella.py`;
- the `.github/...` path rules in `cicd/config.py` (`ci.hooks`, `ci.jobs.uses`),
  and the `.github` scan scope of the `ci.entrypoint` and pins checks;
- the action pins in `core/pins.toml`;
- GitHub Pages, and the `https://<owner>.github.io/<repo>/` site URL;
- the `**CI:** GitHub Actions` line in the rendered `AGENTS.md`.

What is provider-neutral: the task verbs, the stage and job vocabulary, the
`plan` selection logic in `devops/ci.py`, `sonar-project.properties`, and the
`ci.entrypoint` forbidden-tool logic, which already knows ADO's step keys.

## How each GitHub job maps to ADO

The owner's direction (2026-12-20): build what ADO can do, and omit only what it
cannot. Proposed, to be confirmed by [S8.1.1](F8.1-provider-decision.md):

| GitHub today | ADO | Proposal |
| -- | -- | -- |
| Workflows and the composite `setup` action | `azure-pipelines.yml` and `.azure-pipelines/` stage and step templates | Build |
| `plan`, which skips legs already green, through `gh` | The ADO REST builds and artifacts API, with `System.AccessToken` | Build an ADO adapter beside `devops/github.py` |
| gitleaks secret scan | The same binary | Build |
| Sonar, through the scan action | SonarQube Cloud binds to ADO, with pull-request decoration; the scanner CLI through `task` | Build |
| Release: `tag-exists`, `pypi`, `npm`, `nx-dispatch` | A tag pushed with `System.AccessToken`; Azure Artifacts PyPI and npm feeds | Build |
| Nx Cloud agents and `nx-set-shas` | Nx Cloud supports ADO; base and head SHAs from a script | Build |
| Pages | A pipeline artifact; optionally a code wiki | See F8.2 |
| Dependabot | Renovate as a scheduled pipeline | Build (F8.5) |
| actionlint and zizmor | GitHub-only; `check-jsonschema` against the Azure Pipelines schema | Build a substitute (F8.5) |
| dependency-review | `pip-audit` and `pnpm audit` on pull requests; ADO's own dependency scanning is a paid add-on | Omit |
| OSSF Scorecard | Does not support ADO | Omit |
| Build attestations (`attest`) | No equivalent; checksums and the SBOM still ship as artifacts | Omit the attestation |

## Open questions

- **Which Azure DevOps organization and project prove the pipelines?** Every
  feature's run checks need a real one, with a SonarQube Cloud organization
  bound to it and an Azure Artifacts feed. Until the owner names one, each run
  check is listed as owner-run under its feature's acceptance block. Blocks
  S8.1.1.
- **Does one repository ever render both providers?** The proposal is no:
  `provider` picks one, and switching it removes the other provider's files
  through the normal plan. Blocks F8.1's design.
- **Is GitHub Advanced Security for Azure DevOps in reach?** If the client's
  organization has it, its dependency and secret scanning could replace the
  omitted dependency-review job. Answer before F8.5 is briefed.
