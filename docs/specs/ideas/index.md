# Ideas

These are things kiln could do that nobody has agreed to build. They are kept
here so that they are not lost. An idea has no ID and no state, and being on
this list is not permission to start it.

Each row says what the idea is and who would benefit. An idea that needs more
than its row has a page of its own in this folder, with the same name, linked
from the **Idea** column.

When an idea becomes agreed work, its page or its row's summary moves into a new
epic or feature, and both the row and the page are deleted here. They are also
deleted when an idea is dropped.

[Back to the specs](../index.md)

| Idea | Summary | Source |
| -- | -- | -- |
| java-archetype | kiln could create Java repositories, with the same docs layout as the others and the Javadoc placed under `api/`. A team that writes Java would get the standard that Python and Node teams have. | ADR-0012, 2026-10-01 |
| kiln-devops-non-python | `kiln-devops`, the program that decides in CI what to test and release, could also plan Nx and Maven workspaces. Someone who maintains one would have the same planning as a Python workspace. | [ADR-0016](../../adr/ADR-0016.md), 2026-10-18 |
| init-workflow-findings-per-file | When a repository keeps an old workflow beside the generated `ci.yml`, `kiln doctor` could report it once ("retire once its jobs are covered") and not once per offending line. Someone moving a repository to kiln would have a list they can act on: in a trial on pykit, `main.yml` alone gave 27 `ci.entrypoint` errors. | pykit adoption trial, 2026-10-18 |
| [install-before-tag](install-before-tag.md) | CI could install and import each package before it tags a release, and not only afterwards. Anyone who installs the packages would be spared a release that does not work. | Release job review, 2026-10-19 |
| python-lib-version-matrix | A `python-lib` repository could test its published libraries on several Python versions, listed in a configuration key, `[ci] python_versions`. Its maintainer would know that a library works on each version its users run. | CI best-practices review, 2026-10-20 |
| merge-group-trigger | The generated `ci.yml` could also run on `merge_group`, the event GitHub sends for a merge queue. A team that merges through a queue could then use kiln's CI. | CI best-practices review, 2026-10-20 |
| [kiln-pins-freshness](kiln-pins-freshness.md) | Something could tell kiln's maintainer when a GitHub Action that kiln pins has a newer version. Every repository on kiln would benefit, because its actions are only as new as kiln's list. | CI best-practices review, 2026-10-20; Node CI review, 2026-10-31 |
| [kiln-on-pypi](kiln-on-pypi.md) | kiln could be published to PyPI, the public Python package index, as `rn-forge-kiln`. Anyone could then run a named version of kiln without fetching it from git. | Idea `pykit-on-pypi`, 2026-10-26 |
| pykit-direct-url-pin-check | pykit, rn-forge's repository of shared Python libraries, could check that a repository which takes an rn-forge library by a git address pins it properly. That would help repositories that use the libraries without kiln, because kiln's own check, `rn-forge-deps`, covers only repositories made with it; release 1 does not depend on this. | Task files by owner, 2026-10-21 |
| [node-lib-private-repos](node-lib-private-repos.md) | The CI of a `node-lib` could be made to work in a private repository, where some jobs probably fail today. Anyone who keeps a Node library private would benefit; all of rn-forge's are public. | Node CI review, 2026-10-31 |
| node-agents-image | A `node-lib` could choose the machine image its Nx Cloud agents use, by a configuration key or from `.nvmrc`. Its maintainer could then move to another Node major: today kiln writes `ubuntu22.04-node24.14-v1` into `.nx/workflows/agents.yaml`, and editing that line, as the docs of ngkit, rn-forge's Angular libraries, advise, counts as drift. | Node CI review, 2026-10-31 |
| ngkit-shape-empty-stylesheet | `tests/e2e/ngkit_shape.sh`, which builds a sample library repository, could pass `--style=none` to Nx's library generator, which should stop it writing an empty `libs/shape/src/lib/shape/shape.css`. Whoever reads the sample's Sonar results would no longer see `css:S4667`, "Empty source". | Node CI trial, 2026-11-02 |
| [node-setup-pnpm-layout](node-setup-pnpm-layout.md) | The pnpm setup step in a `node-lib`'s CI could be moved to a version that does not warn about an old folder layout. Maintainers would have cleaner logs, and would not be caught out if the warning becomes an error. | Node CI trial, 2026-11-02 |
| [node-scaffold-ignored-builds](node-scaffold-ignored-builds.md) | `kiln new --archetype node-lib` could run without logging a failed step that is expected. Someone creating their first repository would not wonder whether it went wrong. | Node CI trial, 2026-11-02 |
| docs-punycode-deprecation | The `docs` job of a `node-lib` could stop logging `[DEP0040] The punycode module is deprecated`, which comes from a Node dependency. It is harmless, but maintainers would have a cleaner log; trace it to the dependency when that next updates. | Node CI trial, 2026-11-02 |
| agentkit-gitignore-block | agentkit, rn-forge's tool for setting up coding agents, could own a marked block in `.gitignore`, beside kiln's, for the files its skills and configuration write. People who use both would not have to ignore those files by hand; it waits until agentkit is built on kiln, and until then its `sonar-cleanup` skill keeps its findings under `.git/sonar-cleanup/`. | Cutover findings, 2026-11-09 |
| [node-generate-package](node-generate-package.md) | `kiln generate package` could add a library to a `node-lib`, as it already adds a package to a Python repository. Someone adding a library would run one command where there are two manual steps today. | Owner, 2026-11-09 |
| [github-heading-slugs](github-heading-slugs.md) | The docs site could build heading links the way GitHub does. Anyone who reads the docs on GitHub or in an editor would then have links to a section that work there as well as on the site. | Owner, 2026-11-11 |
| [tool-install-section](tool-install-section.md) | The README that kiln writes for a new `python-tool` could say how to install the tool. Its users would find the command where they look first, and its author would not have to write it. | Owner, 2026-12-09 |
| [ado-boards-sync](ado-boards-sync.md) | kiln could copy a repository's epics, features and stories to Azure DevOps Boards. A team that plans its work there would see it without anyone entering it twice. | Owner, 2026-12-11 |
| [nx-cloud-coverage-reuse](nx-cloud-coverage-reuse.md) | When a `node-lib` tests on Nx Cloud, the `sonar` job could reuse the coverage from those tests. Its maintainer would wait less, because today `sonar` runs every project's tests again. | Owner, 2026-12-20, from [F35.7](../epics/E31-E40/E35-ci/F35.7-coverage-and-the-sonar-gate.md) |
| [kiln-devops-own-distribution](kiln-devops-own-distribution.md) | `kiln-devops`, the program that plans CI, could be published on its own, with its own version. A repository could then take a fix to it without upgrading kiln. | [F35.5](../epics/E31-E40/E35-ci/F35.5-the-kiln-devops-planner.md), 2026-12-23 |
| [reasons-for-old-decisions](reasons-for-old-decisions.md) | Some decisions have no recorded reason. The owner could add the ones they remember, so that someone who wonders why kiln does a thing would find out. | Owner decision, 2026-12-28 |
| [refresh-seeded-settings](refresh-seeded-settings.md) | A flag on `kiln apply` could write kiln's current settings over those it wrote once, in files such as `pyproject.toml`, for the developer to review in git. An older repository would gain improvements that only new ones get today, such as tests that run on every core. | Owner, 2026-12-30 |
| [python-version-matches-ci](python-version-matches-ci.md) | kiln could notice when `.python-version` and the Python version in CI differ. The maintainer of a `docs-site` or `node-lib` would be told before pushing, where today CI refuses `uv.lock` although every local check passed. | CI failure in a `docs-site` repository, 2026-12-31 |
