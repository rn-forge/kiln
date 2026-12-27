# Release 1 — kiln generates and self-hosts the Python and web archetypes

|  |  |
| -- | -- |
| **Status** | in progress |

kiln renders `python-app`, `python-tool` and `python-lib` from authored
templates, creates and ships the FastAPI web cells (`python-web-api`, and
`python-web-app` with an Angular frontend), and regenerates its own repo. It
proves that `python-lib`, with its package docs sites, can host pykit (F6.1):
adopting pykit exercises the scaffolding, seeding, CI, docs and tasks end to
end. It also carries kiln's architecture baseline (E12) and the web app's
generated API client (F5.5), moved in from [release-2](../release-2/index.md) on
2026-11-19.

## Entry criteria

- [Release 0](../../release-0/index.md) shipped — **met** 2026-09-12.
- pykit's lifecycle surface has landed
  ([upstream work](../../../specs/index.md#upstream-pins)) — before
  [F3.3](../../../specs/epics/E1-E10/E3-realign-goldens-and-canon/F3.3-python-tool-is-a-tool.md).
- The CI shape is decided ([ADR-0006](../../../adr/ADR-0006.md)).
- `rn-forge-fastapi` is implemented in pykit, and the web packages resolve from
  outside the pykit workspace.
- Django is deferred; FastAPI is the only shipped backend
  ([ADR-0005](../../../adr/ADR-0005.md)).

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F3.1 — Port `golden/python-app` and `golden/python-tool` to the Part E API](../../../specs/epics/E1-E10/E3-realign-goldens-and-canon/F3.1-goldens-on-part-e-api.md) | E3 | Closed |
| [F3.2 — Branch pins during pykit stabilization](../../../specs/epics/E1-E10/E3-realign-goldens-and-canon/F3.2-branch-pins.md) | E3 | Closed |
| [F3.3 — Make `golden/python-tool` a tool](../../../specs/epics/E1-E10/E3-realign-goldens-and-canon/F3.3-python-tool-is-a-tool.md) | E3 | Closed |
| [F3.4 — The canon catches up](../../../specs/epics/E1-E10/E3-realign-goldens-and-canon/F3.4-canon-catches-up.md) | E3 | Closed |
| [F4.1 — The checks, organized by module](../../../specs/epics/E1-E10/E4-generator/F4.1-checks-by-module.md) | E4 | Closed |
| [F4.2 — The `core` module, the config manager and the module contract](../../../specs/epics/E1-E10/E4-generator/F4.2-core-module.md) | E4 | Closed |
| [F4.3 — The concern modules, with templates](../../../specs/epics/E1-E10/E4-generator/F4.3-concern-modules.md) | E4 | Closed |
| [F4.4 — The render matrix, and the goldens leave git](../../../specs/epics/E1-E10/E4-generator/F4.4-render-matrix.md) | E4 | Closed |
| [F4.5 — CLI](../../../specs/epics/E1-E10/E4-generator/F4.5-cli.md) | E4 | Closed |
| [F4.6 — doctor](../../../specs/epics/E1-E10/E4-generator/F4.6-doctor.md) | E4 | Closed |
| [F4.7 — Import contracts](../../../specs/epics/E1-E10/E4-generator/F4.7-import-contracts.md) | E4 | Closed |
| [F4.8 — Self-hosting](../../../specs/epics/E1-E10/E4-generator/F4.8-self-hosting.md) | E4 | Closed |
| [F4.9 — Seeded starter source](../../../specs/epics/E1-E10/E4-generator/F4.9-seeded-starter-source.md) | E4 | Closed |
| [F4.10 — TOML formatting](../../../specs/epics/E1-E10/E4-generator/F4.10-toml-formatting.md) | E4 | Closed |
| [F4.11 — Generated CI enhancements](../../../specs/epics/E1-E10/E4-generator/F4.11-ci-enhancements.md) | E4 | Closed |
| [F4.12 — The task files follow their owners](../../../specs/epics/E1-E10/E4-generator/F4.12-task-files-by-owner.md) | E4 | Closed |
| [F5.1 — Library sets, and the modules gain the web shapes](../../../specs/epics/E1-E10/E5-web-archetypes/F5.1-web-library-sets-and-modules.md) | E5 | Closed |
| [F5.2 — `kiln new` end to end for the web archetypes](../../../specs/epics/E1-E10/E5-web-archetypes/F5.2-kiln-new-web-end-to-end.md) | E5 | Closed |
| [F5.3 — Prove and ship the FastAPI cells](../../../specs/epics/E1-E10/E5-web-archetypes/F5.3-shipped-web-cells.md) | E5 | Closed |
| [F5.5 — The web app generates its API client from the OpenAPI document](../../../specs/epics/E1-E10/E5-web-archetypes/F5.5-web-app-api-client.md) | E5 | Closed |
| [F5.6 — The FastAPI–Angular starter uses a typed page and the generated client](../../../specs/epics/E1-E10/E5-web-archetypes/F5.6-starter-typed-page-and-client.md) | E5 | Closed |
| [F6.1 — `python-lib` can host pykit](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.1-pykit-skeleton.md) | E6 | Closed |
| [F6.3 — The generated CI matches the hardened upstream CI](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.3-hardened-ci.md) | E6 | Closed |
| [F6.4 — `python-lib` renders pykit's discovered workspace pipeline](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.4-workspace-pipeline.md) | E6 | Closed |
| [F6.6 — `kiln init` leaves the gate runnable](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.6-init-leaves-gate-runnable.md) | E6 | Closed |
| [F6.7 — kiln ships the CI planner as `kiln-devops`](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.7-kiln-devops.md) | E6 | Closed |
| [F6.8 — The generated CI takes pykit's Release 7](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.8-pykit-release-7-ci.md) | E6 | Closed |
| [F6.9 — `init` and `config-update` leave an adopted repository alone](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.9-init-leaves-adopted-repo-alone.md) | E6 | Closed |
| [F6.10 — A task verb scans the checked-out branch on SonarCloud](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.10-local-sonar-scan.md) | E6 | Closed |
| [F6.11 — The library-workspace release job runs in `ci.yml`](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.11-pypi-release-in-ci-yml.md) | E6 | Closed |
| [F6.12 — `umbrella` releases only the newest shipped release](../../../specs/epics/E1-E10/E6-rebuild-the-repos/F6.12-umbrella-releases-only-the-newest.md) | E6 | Closed |
| [F7.1 — kiln renders and takes pykit by release tag](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.1-tag-pins.md) | E7 | Closed |
| [F7.2 — The release-1 exit check, and moving a repository's kiln pin](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.2-kiln-release-and-config-upgrade.md) | E7 | Closed |
| [F7.3 — kiln takes pykit's document, template and Markdown helpers](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.3-adopt-pykit-extraction.md) | E7 | Closed |
| [F7.4 — kiln runs beside a repository, not inside its lock](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.4-kiln-runs-beside-the-repository.md) | E7 | Closed |
| [F7.5 — kiln takes pykit from PyPI](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.5-pykit-from-pypi.md) | E7 | Closed |
| [F7.6 — The `python-lib` release job publishes to PyPI](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.6-release-to-pypi.md) | E7 | Closed |
| [F7.7 — kiln installs as a standalone tool, from any ref](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.7-kiln-installs-as-a-tool.md) | E7 | Closed |
| [F7.8 — An existing repository takes a new kiln's pykit floors](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.8-existing-repos-take-the-pin-table.md) | E7 | Closed |
| [F7.10 — An installed kiln, and every `python-tool`, completes on `<TAB>`](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.10-shell-completion.md) | E7 | Closed |
| [F7.11 — Dependabot updates reach `main` through a release, not around it](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.11-dependabot-and-the-release-cut.md) | E7 | Closed |
| [F7.12 — kiln and its archetypes take pykit's Release 17](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.12-pykit-release-17.md) | E7 | Closed |
| [F9.1 — `node-lib` renders ngkit's CI](../../../specs/epics/E1-E10/E9-node-archetypes/F9.1-node-lib-hosts-ngkit-ci.md) | E9 | Closed |
| [F9.2 — One node scaffold](../../../specs/epics/E1-E10/E9-node-archetypes/F9.2-one-node-scaffold.md) | E9 | Closed |
| [F9.3 — Node CI holds for ngkit and for every `node-lib`](../../../specs/epics/E1-E10/E9-node-archetypes/F9.3-node-ci-holds-for-every-node-lib.md) | E9 | Closed |
| [F9.4 — The node CI helpers run from `kiln-devops`](../../../specs/epics/E1-E10/E9-node-archetypes/F9.4-node-helpers-in-kiln-devops.md) | E9 | Closed |
| [F9.5 — What ngkit's cutover found about node-lib releases](../../../specs/epics/E1-E10/E9-node-archetypes/F9.5-node-lib-release-findings.md) | E9 | Closed |
| [F9.6 — Nx Cloud agents can run `task`](../../../specs/epics/E1-E10/E9-node-archetypes/F9.6-nx-cloud-agents-run-task.md) | E9 | Closed |
| [F9.7 — `node-lib` changelogs come from written notes, not commits](../../../specs/epics/E1-E10/E9-node-archetypes/F9.7-node-lib-changelog-from-written-notes.md) | E9 | Closed |
| [F9.8 — Frontend tests pass on Node 25 and later](../../../specs/epics/E1-E10/E9-node-archetypes/F9.8-node-tests-on-newer-node.md) | E9 | Closed |
| [F9.9 — Only a web app's standard names ngkit tarballs](../../../specs/epics/E1-E10/E9-node-archetypes/F9.9-ngkit-tarballs-only-in-web-apps.md) | E9 | Closed |
| [F9.10 — A web app takes ngkit 0.8.0 from npm](../../../specs/epics/E1-E10/E9-node-archetypes/F9.10-ngkit-from-npm.md) | E9 | Closed |
| [F9.11 — The consumer runner resolves workspace peers to the current build](../../../specs/epics/E1-E10/E9-node-archetypes/F9.11-consumer-resolves-workspace-peers.md) | E9 | Closed |
| [F9.12 — `kiln upgrade` floors `@rn-forge/ng-bootstrap`'s Angular peers](../../../specs/epics/E1-E10/E9-node-archetypes/F9.12-ng-bootstrap-peer-floors.md) | E9 | Closed |
| [F11.1 — The docs checks learn package sites](../../../specs/epics/E11-E20/E11-package-docs/F11.1-checks-learn-package-sites.md) | E11 | Closed |
| [F11.2 — `python-lib` repositories carry package docs sites](../../../specs/epics/E11-E20/E11-package-docs/F11.2-python-lib-package-sites.md) | E11 | Closed |
| [F11.3 — `kiln generate package`](../../../specs/epics/E11-E20/E11-package-docs/F11.3-generate-package.md) | E11 | Closed |
| [F11.4 — The docs rules are one standard, and kiln owns them](../../../specs/epics/E11-E20/E11-package-docs/F11.4-cross-repository-rule.md) | E11 | Closed |
| [F11.5 — CI deploys versioned package sites](../../../specs/epics/E11-E20/E11-package-docs/F11.5-deploy-package-sites.md) | E11 | Closed |
| [F12.1 — The catalogue, and the Python records](../../../specs/epics/E11-E20/E12-architecture-baseline/F12.1-python-baseline.md) | E12 | Closed |
| [F12.2 — The web records, and a starter that follows them](../../../specs/epics/E11-E20/E12-architecture-baseline/F12.2-web-baseline.md) | E12 | Closed |
| [F12.3 — The commands record](../../../specs/epics/E11-E20/E12-architecture-baseline/F12.3-commands-record.md) | E12 | Closed |
| [F13.1 — Derived regions, starting with the nav](../../../specs/epics/E11-E20/E13-docs-work-model/F13.1-derived-regions.md) | E13 | Closed |
| [F13.2 — The board and Scope regions, and metadata checks](../../../specs/epics/E11-E20/E13-docs-work-model/F13.2-board-and-scope.md) | E13 | Closed |
| [F13.3 — The seeded rules and kiln's own docs adopt the model](../../../specs/epics/E11-E20/E13-docs-work-model/F13.3-adopt-the-model.md) | E13 | Closed |
| [F13.4 — Ideas live in a folder, one page per large idea](../../../specs/epics/E11-E20/E13-docs-work-model/F13.4-ideas-folder.md) | E13 | Closed |
| [F14.1 — Area tabs, the epic ranges and the epic list](../../../specs/epics/E11-E20/E14-site-navigation/F14.1-tabbed-navigation.md) | E14 | Closed |
| [F14.2 — Epic and feature summary tables](../../../specs/epics/E11-E20/E14-site-navigation/F14.2-work-summaries.md) | E14 | Closed |
| [F15.1 — The check model](../../../specs/epics/E11-E20/E15-ci-standard/F15.1-check-model.md) | E15 | Closed |
| [F15.2 — The licences check](../../../specs/epics/E11-E20/E15-ci-standard/F15.2-licences-check.md) | E15 | Closed |
| [F15.3 — The secret scan](../../../specs/epics/E11-E20/E15-ci-standard/F15.3-secret-scan.md) | E15 | Closed |
| [F15.4 — Internal ranges](../../../specs/epics/E11-E20/E15-ci-standard/F15.4-internal-ranges.md) | E15 | Closed |
| [F15.5 — The umbrella release](../../../specs/epics/E11-E20/E15-ci-standard/F15.5-umbrella-release.md) | E15 | Closed |
| [F15.6 — OpenSSF Scorecard](../../../specs/epics/E11-E20/E15-ci-standard/F15.6-scorecard.md) | E15 | Closed |
| [F15.7 — Repository-owned workflows](../../../specs/epics/E11-E20/E15-ci-standard/F15.7-repo-owned-workflows.md) | E15 | Closed |
| [F15.8 — Every archetype on the one-workflow contract](../../../specs/epics/E11-E20/E15-ci-standard/F15.8-one-workflow-contract.md) | E15 | Closed |
| [F15.9 — The docs job deploys its Pages artifact, first time or on re-run](../../../specs/epics/E11-E20/E15-ci-standard/F15.9-pages-artifact-per-attempt.md) | E15 | Closed |
| [F15.10 — Dependabot ignores every pinned action, sub-path actions included](../../../specs/epics/E11-E20/E15-ci-standard/F15.10-dependabot-ignores-sub-path-pins.md) | E15 | Closed |
| [F16.1 — Opinionated `init`](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.1-opinionated-init.md) | E16 | Closed |
| [F16.2 — kiln owns `mkdocs.yml`](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.2-kiln-owns-mkdocs.md) | E16 | Closed |
| [F16.3 — The cutover SOP](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.3-cutover-sop.md) | E16 | Closed |
| [F16.4 — Generated-file hygiene](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.4-generated-file-hygiene.md) | E16 | Closed |
| [F16.5 — Rebuild an existing repository on kiln, and port it](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.5-rebuild-and-port.md) | E16 | Closed |
| [F16.6 — What the cutover rehearsals found](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.6-cutover-rehearsal-findings.md) | E16 | Closed |
| [F16.7 — What the cutover found](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.7-cutover-findings.md) | E16 | Closed |
| [F16.8 — Retire `kiln init`](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.8-retire-kiln-init.md) | E16 | Closed |
| [F16.9 — What the overlay cutovers found](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.9-overlay-cutover-findings.md) | E16 | Closed |
| [F16.10 — Agent instructions live in AGENTS.md](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.10-agent-instructions-in-agents-md.md) | E16 | Closed |
| [F16.11 — A repository's identity follows its config](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.11-identity-follows-the-config.md) | E16 | Closed |
| [F17.1 — The task surface says what it is](../../../specs/epics/E11-E20/E17-task-standard/F17.1-task-surface.md) | E17 | Closed |
| [F17.2 — One grammar for the CI surface, and one home for check policy](../../../specs/epics/E11-E20/E17-task-standard/F17.2-ci-task-grammar.md) | E17 | Closed |
| [F17.3 — A faster gate](../../../specs/epics/E11-E20/E17-task-standard/F17.3-a-faster-gate.md) | E17 | Closed |
| [F17.4 — `task sync` trims the environments, and `task clean` removes everything regenerable](../../../specs/epics/E11-E20/E17-task-standard/F17.4-sync-and-clean.md) | E17 | Closed |
| [F17.5 — `task kiln:upgrade` does not prune the cache kiln runs from](../../../specs/epics/E11-E20/E17-task-standard/F17.5-upgrade-skips-the-prune.md) | E17 | Closed |
| [F18.1 — Tests named by behaviour](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.1-tests-named-by-behaviour.md) | E18 | Closed |
| [F18.2 — Spec IDs out of the code and the docs outside the specs](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.2-ids-out-of-code-and-docs.md) | E18 | Closed |
| [F18.3 — One epic per area](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.3-area-epics.md) | E18 | Active |
| [F18.5 — Tests that survive a refactor](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.5-tests-survive-a-refactor.md) | E18 | Closed |
| [F18.6 — `commands` is a package, one module per command](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.6-commands-package.md) | E18 | Closed |
| [F18.7 — One owner per concept](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.7-one-owner-per-concept.md) | E18 | Closed |
| [F18.8 — Modules meet only through composition](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.8-modules-meet-through-composition.md) | E18 | Closed |
| [F18.9 — Large files split by job](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.9-large-files-split.md) | E18 | Closed |
| [F18.10 — The defects the reviews confirmed](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.10-review-defects.md) | E18 | Closed |
| [F18.11 — Checks police the repository, not kiln's output](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.11-checks-police-repository-content.md) | E18 | Closed |
| [F18.12 — The review defects release 1 takes](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.12-release-1-review-defects.md) | E18 | Closed |
| [F18.13 — Build briefs outside the record](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.13-build-briefs-outside-the-record.md) | E18 | Closed |
| [F18.14 — A kiln pin is a commit](../../../specs/epics/E11-E20/E18-kiln-simplification/F18.14-a-pin-is-a-commit.md) | E18 | Closed |
| [F19.1 — YAML has a formatter, and kiln's own files pass it](../../../specs/epics/E11-E20/E19-formatting-standard/F19.1-yaml-formatter.md) | E19 | Closed |
| [F19.2 — The nav block is a plain `ManagedBlock`](../../../specs/epics/E11-E20/E19-formatting-standard/F19.2-nav-block-end-indent.md) | E19 | Closed |
| [F19.3 — The epic list's jump links survive mdformat at any length](../../../specs/epics/E11-E20/E19-formatting-standard/F19.3-epic-list-jump-links.md) | E19 | Closed |
| [F19.4 — The FastAPI starter's imports pass ruff at any package name](../../../specs/epics/E11-E20/E19-formatting-standard/F19.4-fastapi-starter-imports.md) | E19 | Closed |
| [F20.1 — kiln writes and checks only its block](../../../specs/epics/E11-E20/E20-blocks-only-instruction-files/F20.1-blocks-only.md) | E20 | Closed |
| [F20.2 — kiln's block links the README](../../../specs/epics/E11-E20/E20-blocks-only-instruction-files/F20.2-block-links-readme.md) | E20 | Closed |
| [F21.1 — The evidence record](../../../specs/epics/E21-E30/E21-release-security-evidence/F21.1-evidence-record.md) | E21 | Closed |
| [F21.2 — The evidence page and the umbrella release](../../../specs/epics/E21-E30/E21-release-security-evidence/F21.2-evidence-page.md) | E21 | Closed |
| [F22.1 — Read and filter the map](../../../specs/epics/E21-E30/E22-pykit-replacement-bans/F22.1-read-and-filter-the-map.md) | E22 | Closed |
| [F22.2 — Render the bans into pyproject.toml](../../../specs/epics/E21-E30/E22-pykit-replacement-bans/F22.2-render-banned-api.md) | E22 | Closed |
| [F22.3 — rn-forge-deps warns on a replaced dependency](../../../specs/epics/E21-E30/E22-pykit-replacement-bans/F22.3-deps-warning.md) | E22 | Closed |
| [F22.4 — kiln migrates its own code and turns the rule on](../../../specs/epics/E21-E30/E22-pykit-replacement-bans/F22.4-kiln-adopts-the-bans.md) | E22 | Closed |
| [F22.5 — The document parsers are banned outright, and their contract retires](../../../specs/epics/E21-E30/E22-pykit-replacement-bans/F22.5-document-parser-bans.md) | E22 | Closed |
| [F23.1 — One command shape](../../../specs/epics/E21-E30/E23-command-surface/F23.1-one-command-shape.md) | E23 | Closed |
| [F23.2 — `kiln new` asks for what it needs](../../../specs/epics/E21-E30/E23-command-surface/F23.2-new-asks.md) | E23 | Closed |
| [F23.3 — `kiln configure` walks the config schema](../../../specs/epics/E21-E30/E23-command-surface/F23.3-configure.md) | E23 | Closed |
| [F23.4 — `--version` on kiln and the CLIs it generates](../../../specs/epics/E21-E30/E23-command-surface/F23.4-version-flag.md) | E23 | Closed |
| [F23.5 — `kiln apply` asks what to overwrite](../../../specs/epics/E21-E30/E23-command-surface/F23.5-apply-asks-what-to-overwrite.md) | E23 | Closed |
| [F23.6 — `kiln new` asks with menus](../../../specs/epics/E21-E30/E23-command-surface/F23.6-new-asks-with-menus.md) | E23 | Closed |
| [F23.7 — Doctor's JSON carries every finding field](../../../specs/epics/E21-E30/E23-command-surface/F23.7-doctor-json-carries-every-finding-field.md) | E23 | Closed |
| [F23.8 — kiln's CLI takes root and subcommand options through the command context](../../../specs/epics/E21-E30/E23-command-surface/F23.8-options-through-the-command-context.md) | E23 | Closed |
| [F23.9 — Extension keys reach generated tools](../../../specs/epics/E21-E30/E23-command-surface/F23.9-extension-keys-reach-generated-tools.md) | E23 | Closed |
| [F23.10 — `kiln apply` refreshes config.toml's comments](../../../specs/epics/E21-E30/E23-command-surface/F23.10-apply-refreshes-config-comments.md) | E23 | Closed |
| [F23.11 — The standard names every doctor check, without a count](../../../specs/epics/E21-E30/E23-command-surface/F23.11-the-standard-names-every-check.md) | E23 | Closed |
| [F23.12 — `kiln apply` drops a removed key's provenance](../../../specs/epics/E21-E30/E23-command-surface/F23.12-apply-prunes-removed-config-keys.md) | E23 | Closed |
| [F23.13 — `kiln upgrade` reconciles the way `kiln apply` does](../../../specs/epics/E21-E30/E23-command-surface/F23.13-upgrade-reconciles-as-apply-does.md) | E23 | Closed |
| [F23.14 — `kiln upgrade` survives the epic relink](../../../specs/epics/E21-E30/E23-command-surface/F23.14-upgrade-survives-the-epic-relink.md) | E23 | Closed |
| [F24.1 — `task version` bumps a Python package](../../../specs/epics/E21-E30/E24-releasing-runbook/F24.1-version-bumps-in-python.md) | E24 | Closed |
| [F24.2 — The managed releasing runbook and its seeded companion](../../../specs/epics/E21-E30/E24-releasing-runbook/F24.2-the-releasing-runbook.md) | E24 | Closed |
| [F24.3 — pykit and ngkit adopt the runbook](../../../specs/epics/E21-E30/E24-releasing-runbook/F24.3-pykit-and-ngkit-adopt.md) | E24 | Closed |
| [F24.4 — `task version` writes the heading doctor checks](../../../specs/epics/E21-E30/E24-releasing-runbook/F24.4-task-version-writes-the-heading-doctor-checks.md) | E24 | Closed |
| [F24.5 — The runbook says how a release absorbs Dependabot updates](../../../specs/epics/E21-E30/E24-releasing-runbook/F24.5-the-runbook-absorbs-dependabot-updates.md) | E24 | Closed |
| [F25.1 — `sonar` skips a change that touches only `docs/`](../../../specs/epics/E21-E30/E25-ci-run-time/F25.1-sonar-skips-docs-only-changes.md) | E25 | Closed |
| [F25.2 — A change only to documentation runs no package tests, smoke or scan, on every archetype](../../../specs/epics/E21-E30/E25-ci-run-time/F25.2-docs-only-changes-run-no-tests.md) | E25 | Closed |
| [F25.3 — `sonar` reuses the coverage the test jobs measured](../../../specs/epics/E21-E30/E25-ci-run-time/F25.3-sonar-reuses-coverage.md) | E25 | Closed |
| [F26.1 — Epics live in range folders](../../../specs/epics/E21-E30/E26-epic-range-folders/F26.1-epics-live-in-range-folders.md) | E26 | Closed |
| [F26.2 — The epic list shows open epics by status](../../../specs/epics/E21-E30/E26-epic-range-folders/F26.2-epic-list-by-status.md) | E26 | Closed |
| [F26.3 — Releases live in range folders](../../../specs/epics/E21-E30/E26-epic-range-folders/F26.3-releases-live-in-range-folders.md) | E26 | Closed |
| [F27.1 — `kiln new --archetype docs-site` renders a docs-only repository](../../../specs/epics/E21-E30/E27-docs-site-archetype/F27.1-docs-site-archetype.md) | E27 | Closed |
| [F28.1 — Committed render snapshots](../../../specs/epics/E21-E30/E28-release-1-reset/F28.1-render-snapshots.md) | E28 | Closed |
| [F28.2 — Migrations in one package](../../../specs/epics/E21-E30/E28-release-1-reset/F28.2-migrations-package.md) | E28 | Closed |
| [F28.3 — Shared constants and utilities](../../../specs/epics/E21-E30/E28-release-1-reset/F28.3-constants-and-utilities.md) | E28 | Closed |
| [F28.4 — A static config schema and a sparse `config.toml`](../../../specs/epics/E21-E30/E28-release-1-reset/F28.4-static-schema-sparse-config.md) | E28 | Closed |
| [F28.5 — The `[archetype]` table, flattened](../../../specs/epics/E21-E30/E28-release-1-reset/F28.5-flat-archetype-table.md) | E28 | Closed |
| [F28.6 — Archetype capabilities in the manifest](../../../specs/epics/E21-E30/E28-release-1-reset/F28.6-archetype-capabilities.md) | E28 | Closed |
| [F28.7 — Each module owns the tooling it needs](../../../specs/epics/E21-E30/E28-release-1-reset/F28.7-module-tooling.md) | E28 | Closed |
| [F28.8 — Templates composed from parts](../../../specs/epics/E21-E30/E28-release-1-reset/F28.8-templates-from-parts.md) | E28 | Closed |
| [F28.9 — Options no repository sets, removed](../../../specs/epics/E21-E30/E28-release-1-reset/F28.9-unused-options-removed.md) | E28 | Closed |
| [F28.10 — A test suite that follows the code](../../../specs/epics/E21-E30/E28-release-1-reset/F28.10-tests-follow-the-code.md) | E28 | Closed |
| [F28.11 — One version, on the package that ships](../../../specs/epics/E21-E30/E28-release-1-reset/F28.11-one-version-per-shipped-package.md) | E28 | Closed |
| [F28.12 — No-package repositories carry no Python tooling, old ones included](../../../specs/epics/E21-E30/E28-release-1-reset/F28.12-no-package-docs-and-migration.md) | E28 | Closed |
| [F29.1 — Internal packages in the web archetypes](../../../specs/epics/E21-E30/E29-internal-packages/F29.1-web-internal-packages.md) | E29 | Closed |
| [F29.2 — Internal packages in `python-app` and `python-tool`](../../../specs/epics/E21-E30/E29-internal-packages/F29.2-app-internal-packages.md) | E29 | Closed |
| [F30.1 — kiln ships numbered releases](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.1-kiln-ships-releases.md) | E30 | Closed |
| [F30.2 — Layout rules leave the decision log](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.2-layout-rules-leave-the-decision-log.md) | E30 | Closed |
| [F30.3 — Override keys earn their place](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.3-override-keys-earn-their-place.md) | E30 | Closed |
| [F30.4 — The CI planner's boundary](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.4-the-ci-planner-boundary.md) | E30 | Closed |
| [F30.5 — The work-item model's boundary](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.5-the-work-item-model-boundary.md) | E30 | Closed |
| [F30.6 — Release coupling with pykit and ngkit](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.6-coupling-with-pykit-and-ngkit.md) | E30 | Closed |
| [F30.7 — Every archetype has an adopter](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.7-archetypes-have-adopters.md) | E30 | Closed |
| [F30.8 — The composer is a layer the import contracts check](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.8-the-composer-is-a-layer.md) | E30 | Closed |
| [F30.9 — One undo for an apply](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.9-one-undo-for-an-apply.md) | E30 | Closed |
| [F30.10 — Migrations retire by measurement](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.10-migrations-retire-by-measurement.md) | E30 | Closed |
| [F30.11 — The working branch is checked](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.11-the-working-branch-is-checked.md) | E30 | Closed |
| [F30.12 — One helper per job](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.12-one-helper-per-job.md) | E30 | Closed |
| [F30.13 — `kiln-devops` fails one way](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.13-kiln-devops-fails-one-way.md) | E30 | Closed |
| [F30.14 — Coverage counts branches](../../../specs/epics/E21-E30/E30-a-smaller-kiln/F30.14-coverage-counts-branches.md) | E30 | Closed |
| [F31.1 — The archetype catalogue and its selectors](../../../specs/epics/E31-E40/E31-archetypes/F31.1-catalogue-and-selectors.md) | E31 | Closed |
| [F31.2 — A new Python repository](../../../specs/epics/E31-E40/E31-archetypes/F31.2-new-python-repository.md) | E31 | Closed |
| [F31.3 — A new web repository](../../../specs/epics/E31-E40/E31-archetypes/F31.3-web-repository.md) | E31 | Closed |
| [F31.4 — One node scaffold](../../../specs/epics/E31-E40/E31-archetypes/F31.4-one-node-scaffold.md) | E31 | Closed |
| [F31.5 — Internal packages in applications](../../../specs/epics/E31-E40/E31-archetypes/F31.5-internal-packages.md) | E31 | Closed |
| [F31.6 — Hosting an existing library workspace](../../../specs/epics/E31-E40/E31-archetypes/F31.6-hosting-a-library-workspace.md) | E31 | Closed |
| [F32.1 — The canon](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.1-the-canon.md) | E32 | Closed |
| [F32.2 — The render matrix](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.2-the-render-matrix.md) | E32 | Closed |
| [F32.3 — Committed render snapshots](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.3-render-snapshots.md) | E32 | Closed |
| [F32.4 — A suite that follows the code](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.4-a-suite-that-follows-the-code.md) | E32 | Closed |
| [F32.5 — What a new repository starts with](../../../specs/epics/E31-E40/E32-render-matrix-and-tests/F32.5-what-a-new-repository-starts-with.md) | E32 | Closed |
| [F33.1 — The configuration file](../../../specs/epics/E31-E40/E33-generator-core/F33.1-configuration.md) | E33 | Closed |
| [F33.2 — Modules and the composer](../../../specs/epics/E31-E40/E33-generator-core/F33.2-modules-and-composer.md) | E33 | Closed |
| [F33.3 — Templates and what they render](../../../specs/epics/E31-E40/E33-generator-core/F33.3-templates.md) | E33 | Closed |
| [F33.4 — Ownership and drift](../../../specs/epics/E31-E40/E33-generator-core/F33.4-ownership-and-drift.md) | E33 | Closed |
| [F33.5 — Recovering a failed apply](../../../specs/epics/E31-E40/E33-generator-core/F33.5-recovery.md) | E33 | Closed |
| [F33.6 — kiln generates itself](../../../specs/epics/E31-E40/E33-generator-core/F33.6-self-hosting.md) | E33 | Closed |
| [F33.7 — One definition for each shared rule](../../../specs/epics/E31-E40/E33-generator-core/F33.7-shared-definitions.md) | E33 | Closed |
| [F34.1 — The task surface](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.1-the-task-surface.md) | E34 | Closed |
| [F34.2 — Extending the task surface](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.2-extending-the-task-surface.md) | E34 | Closed |
| [F34.3 — The gate](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.3-the-gate.md) | E34 | Closed |
| [F34.4 — sync and clean](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.4-sync-and-clean.md) | E34 | Closed |
| [F34.5 — One formatter for each file type](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.5-one-formatter-for-each-file-type.md) | E34 | Closed |
| [F34.6 — A fast gate](../../../specs/epics/E31-E40/E34-tasks-and-formatting/F34.6-a-fast-gate.md) | E34 | Closed |
| [F35.1 — One workflow and its stages](../../../specs/epics/E31-E40/E35-ci/F35.1-one-workflow-and-its-stages.md) | E35 | Closed |
| [F35.2 — The check registry and the dependency checks](../../../specs/epics/E31-E40/E35-ci/F35.2-the-check-registry-and-dependency-checks.md) | E35 | Closed |
| [F35.3 — Workflow and supply-chain security](../../../specs/epics/E31-E40/E35-ci/F35.3-workflow-and-supply-chain-security.md) | E35 | Closed |
| [F35.4 — Extending the generated CI by reference](../../../specs/epics/E31-E40/E35-ci/F35.4-extending-the-generated-ci.md) | E35 | Closed |
| [F35.5 — The kiln-devops planner](../../../specs/epics/E31-E40/E35-ci/F35.5-the-kiln-devops-planner.md) | E35 | Closed |
| [F35.6 — What a Python run selects and tests](../../../specs/epics/E31-E40/E35-ci/F35.6-what-a-python-run-selects-and-tests.md) | E35 | Closed |
| [F35.7 — Coverage and the Sonar gate](../../../specs/epics/E31-E40/E35-ci/F35.7-coverage-and-the-sonar-gate.md) | E35 | Closed |
| [F35.8 — CI for a Node library](../../../specs/epics/E31-E40/E35-ci/F35.8-node-library-ci.md) | E35 | Closed |
| [F35.9 — Publishing from CI](../../../specs/epics/E31-E40/E35-ci/F35.9-publishing-from-ci.md) | E35 | Closed |
| [F36.1 — The site configuration](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.1-site-configuration.md) | E36 | Closed |
| [F36.2 — Navigation and areas](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.2-navigation.md) | E36 | Closed |
| [F36.3 — Docs rules and checks](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.3-rules-and-checks.md) | E36 | Closed |
| [F36.4 — Package docs sites](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.4-package-sites.md) | E36 | Closed |
| [F36.5 — Work items](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.5-work-items.md) | E36 | Closed |
| [F36.6 — Derived tables](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.6-derived-regions.md) | E36 | Closed |
| [F36.7 — Instruction files](../../../specs/epics/E31-E40/E36-docs-and-work-items/F36.7-instruction-files.md) | E36 | Closed |
| [F37.1 — The check registry and the ownership boundary](../../../specs/epics/E31-E40/E37-doctor/F37.1-check-registry-and-ownership.md) | E37 | Closed |
| [F37.2 — The doctor report](../../../specs/epics/E31-E40/E37-doctor/F37.2-doctor-report.md) | E37 | Closed |
| [F37.3 — Where doctor runs](../../../specs/epics/E31-E40/E37-doctor/F37.3-where-doctor-runs.md) | E37 | Closed |
| [F38.1 — The command set](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.1-command-set.md) | E38 | Closed |
| [F38.2 — Creating a repository](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.2-creating-a-repository.md) | E38 | Closed |
| [F38.3 — Keeping a repository current](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.3-changing-a-repository.md) | E38 | Closed |
| [F38.4 — The pinned kiln](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.4-the-kiln-pin.md) | E38 | Closed |
| [F38.5 — Upgrading a repository](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.5-kiln-upgrade.md) | E38 | Closed |
| [F38.6 — kiln as an installed tool](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.6-kiln-as-a-tool.md) | E38 | Closed |
| [F38.7 — Migrations](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.7-migrations.md) | E38 | Closed |
| [F38.8 — Moving an existing repository onto kiln](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.8-moving-an-existing-repository.md) | E38 | Closed |
| [F38.9 — A generated repository works as generated](../../../specs/epics/E31-E40/E38-commands-and-upgrade/F38.9-generated-repository-works.md) | E38 | Closed |
| [F39.1 — kiln on the rn-forge libraries](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.1-kiln-on-pykit.md) | E39 | Closed |
| [F39.2 — A repository's rn-forge dependencies](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.2-repository-dependencies.md) | E39 | Closed |
| [F39.3 — One version, on the package that ships](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.3-one-version.md) | E39 | Closed |
| [F39.4 — Modules that pykit replaces are banned](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.4-replacement-bans.md) | E39 | Closed |
| [F39.5 — Import contracts](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.5-import-contracts.md) | E39 | Closed |
| [F39.6 — The architecture baseline](../../../specs/epics/E31-E40/E39-dependencies-and-baseline/F39.6-architecture-baseline.md) | E39 | Closed |
| [F40.1 — Versioning and changelogs](../../../specs/epics/E31-E40/E40-releases/F40.1-versioning-and-changelogs.md) | E40 | Closed |
| [F40.2 — Publishing to PyPI](../../../specs/epics/E31-E40/E40-releases/F40.2-publishing-to-pypi.md) | E40 | Closed |
| [F40.3 — Releasing a node library](../../../specs/epics/E31-E40/E40-releases/F40.3-releasing-a-node-library.md) | E40 | Closed |
| [F40.4 — The umbrella release](../../../specs/epics/E31-E40/E40-releases/F40.4-the-umbrella-release.md) | E40 | Closed |
| [F40.5 — Security evidence for a release](../../../specs/epics/E31-E40/E40-releases/F40.5-security-evidence.md) | E40 | Closed |
| [F40.6 — The releasing runbook and Dependabot](../../../specs/epics/E31-E40/E40-releases/F40.6-the-releasing-runbook.md) | E40 | Closed |

<!-- END derived scope -->

## Decisions

- [ADR-0010](../../../adr/ADR-0010.md) — proposed 2026-09-28, revised
  2026-11-19: the canon carries an architecture baseline, as managed records
  under `docs/adr/kiln/` (E12).
- [ADR-0001–ADR-0007](../../../adr/index.md) — 2026-09-13 to 2026-09-15: the
  decision log renumbered and consolidated.
- [ADR-0005](../../../adr/ADR-0005.md) — 2026-09-17: the web selectors are
  `--backend` and `--frontend`; the shipped cells are FastAPI and FastAPI +
  Angular.
- [ADR-0008](../../../adr/ADR-0008.md) — 2026-09-26: only published packages get
  their own docs site.
- [ADR-0009](../../../adr/ADR-0009.md) — 2026-09-26: a repository's specs are
  accepted inside that repository.
- [ADR-0003](../../../adr/ADR-0003.md) — 2026-10-01: generated regions, derived
  from the repository's inputs and never hashed.
- [ADR-0011](../../../adr/ADR-0011.md) — 2026-10-01: work is tracked as Azure
  DevOps-shaped work items.
- [ADR-0012](../../../adr/ADR-0012.md) — 2026-10-01: every repository publishes
  one MkDocs site.
- [ADR-0013](../../../adr/ADR-0013.md) — 2026-10-14: the docs site navigates by
  area tabs, and work pages open with derived summaries.
- [ADR-0014](../../../adr/ADR-0014.md) — 2026-10-14, revised 2026-10-16: a
  library workspace's CI is planned by rn-forge-devops.
- [ADR-0015](../../../adr/ADR-0015.md) — 2026-10-14: `node-lib` renders ngkit's
  CI.
- [ADR-0017](../../../adr/ADR-0017.md) — 2026-10-22, revised 2026-10-26: the CI
  planner ships inside kiln as `kiln-devops`.
- [ADR-0018](../../../adr/ADR-0018.md) — 2026-10-25, revised 2026-10-31:
  rn-forge dependencies are version ranges from PyPI.
- [ADR-0016](../../../adr/ADR-0016.md) — revised 2026-11-04: one CI standard for
  every archetype, with a check registry.

## Breaking changes

- Every repository on kiln gains kiln's architecture records under
  `docs/adr/kiln/` and the `dependencies-point-inward` contract in
  `.importlinter` at its next pin (F12.1). Code that imports upward fixes the
  import, or records an ADR that supersedes ARCH-0001.
- A FastAPI repository's `.importlinter` also gains
  `framework-stays-at-the-edge`: `domain` and `services` may not import
  FastAPI or Starlette (F12.2).
- A FastAPI `python-web-app` checks its generated API client in `task lint`;
  commit the client after `task web:client` (F5.5).
- A change only to documentation (`docs/`, `mkdocs.yml` and top-level Markdown,
  at the root or of a member) runs no package tests, smoke or scan (F25.2). A
  test that reads one of those files no longer runs on such a change: mark it
  and declare it as a `[tool.workspace-ci.suites]` suite, as kiln does with
  `docs`.

## Progress

As of 2026-12-12, every feature in scope is closed; F25.2, added that day, was
the last. pykit and ngkit have cut over and are pinned to kiln by SHA. There is
no tag (owner decision, 2026-11-19): release 1 ships when the owner lands
`feature/v1` on `main`, and repositories then follow `main`
([F7.9](../../../specs/epics/E1-E10/E7-pykit-release-pin-flip/F7.9-repos-follow-main.md),
release 2).

On 2026-12-20 the owner added E8 (the Azure DevOps CI provider, every archetype:
F8.1–F8.5), F25.3 and F28.12 to this release. E8's features carry open questions
to settle in a later session before any is briefed.

On 2026-12-26 the owner moved E8 to [release-2](../release-2/index.md) and took
up F18.3, the last feature before `feature/v1` lands on `main`.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](3\.[1-4]|4\.[1-9]|5\.[1-35]|6\.[134]|7\.1|9\.1|11\.[1-5]|13\.[1-3]|14\.[12]|12\.[12])'
```

## Exit criteria

- E3, E4 and E5 acceptance blocks pass: the FastAPI cells are proved and
  shipped.
- F11.1–F11.5, F13.1–F13.3 and F14.1–F14.2 acceptance blocks pass.
- F6.1's acceptance block passes: a pykit-shaped repository passes its own gate
  ([ADR-0009](../../../adr/ADR-0009.md)).
- F6.3, F6.4, F6.7, F6.8 and F6.9 acceptance blocks pass: the generated CI is
  pykit's workspace pipeline, and `init` and `apply` write no starter source
  into an adopted repository.
- F7.1, F7.5 and F7.6 acceptance blocks pass, F7.6's two run checks excepted:
  they follow the cut.
- E9's `node-lib` features pass their acceptance blocks: an ngkit-shaped
  repository passes its own gate and renders ngkit's CI.
- Every open question on an in-scope feature is answered, as an ADR or as a
  rejected option recorded on the feature.
- The cutover SOP has run on pykit and then ngkit. The owner decides when
  release 1 ships.
- [E15](../../../specs/epics/E11-E20/E15-ci-standard/index.md)'s acceptance
  blocks pass: every archetype runs the one stage vocabulary from `ci.yml`.
- F12.1, F12.2 and F5.5's acceptance holds: kiln's architecture baseline renders
  and its contracts bite, and the web app's API client is generated.
- [E16](../../../specs/epics/E11-E20/E16-init-adopts-by-overwrite/index.md)'s
  acceptance blocks pass: `init` is retired and the cutover SOP is the overlay
  ([ADR-0019](../../../adr/ADR-0019.md)).

## Shipped

Proved 2026-11-03 at `be9429e` on `feature/v1`. kiln's CI at that commit:
[run 41590472355](https://github.com/rn-forge/kiln/actions/runs/41590472355),
green with Sonar's quality gate.

Each block ran locally in a clean worktree after `task setup`. F6.1 and F6.7 ran
with pykit's `feature/release-8`, which carries the rn-forge-devops guides page.
Exit `0` for every block:

| Exit criterion | Blocks |
| -- | -- |
| E3, E4, E5 | E3, E4, E5 |
| E4's features | F4.2–F4.9, F4.11, F4.12 |
| E5's features | F5.1–F5.3 |
| F6.1, F6.3, F6.4, F6.6–F6.9 | F6.1, F6.3, F6.4, F6.6, F6.7, F6.8, F6.9 |
| F7.1, F7.4–F7.6 | F7.1, F7.4, F7.5, F7.6 |
| E9's `node-lib` features | F9.1, F9.2, F9.3 |
| F11.1–F11.5, and E11 | F11.1–F11.5, E11 |
| F13.1–F13.3 | F13.1, F13.2, F13.3 |
| F14.1–F14.2 | F14.1, F14.2 |

**Not re-run, superseded:** F3.1–F3.4 by E3's block; F4.1 by E4's block; F7.3 by
F7.5's. F4.10, F7.2 and F13.4 have no block.

**GitHub runs the shaped repositories ask for:**

- pykit-shape:
  [run 41549190853](https://github.com/rn-forge/pykit-shape/actions/runs/41549190853).
- ngkit-shape:
  [run 41564051289](https://github.com/rn-forge/ngkit-shape/actions/runs/41564051289),
  attempt 2.

**Checked after the cut:**

- On kiln's first default-branch push after the merge, the `release` job's
  `release-state` step reports the version's state.
- pykit's cutover dispatches a `testpypi` run, and its next push to `main`
  uploads to pypi.org.
