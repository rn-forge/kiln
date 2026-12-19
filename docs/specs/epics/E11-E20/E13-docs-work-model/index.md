# E13 — The docs work model and derived regions

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-10-01 |
| **Closed Date** | 2026-10-23 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F13.1 — Derived regions, starting with the nav](F13.1-derived-regions.md) | Closed | release-1 | 1 Closed |
| [F13.2 — The board and Scope regions, and metadata checks](F13.2-board-and-scope.md) | Closed | release-1 | 2 Closed |
| [F13.3 — The seeded rules and kiln's own docs adopt the model](F13.3-adopt-the-model.md) | Closed | release-1 | 2 Closed |
| [F13.4 — Ideas live in a folder, one page per large idea](F13.4-ideas-folder.md) | Closed | release-1 | 1 Closed |

<!-- END derived features -->

Release: [release-1](../../../../releases/R1-R10/release-1/index.md) ·
Decisions: [ADR-0003](../../../../adr/ADR-0003.md) (revised),
[ADR-0011](../../../../adr/ADR-0011.md) (revised),
[ADR-0012](../../../../adr/ADR-0012.md)

Reopened on 2026-10-21 for [F13.4](F13.4-ideas-folder.md), which replaces
`ideas.md` with an `ideas/` folder before other repositories adopt the model.
F13.1–F13.3 closed on 2026-10-01, and F13.4 on 2026-10-23.

kiln's docs model has two weaknesses. The `mkdocs.yml` nav is generated, but
`state.json` hashes it as a kiln-owned block, so every new page makes the
baseline stale. Spec and release status is also written twice, on the feature
and on its release page's scope row, and only a reviewer's eye keeps the two in
step. This epic makes the nav, the spec board and each release's Scope table
**derived regions**: derived from the repository's own pages, checked by
regenerating them, never hashed. It also moves the seeded rules, and kiln's own
docs, to Azure DevOps-shaped work items. [design.md](design.md) holds the keys,
the rules, the finding codes and the region shapes, verbatim.

**Dependencies.** F13.1 depends on the owner accepting ADR-0003's revision,
ADR-0011 and ADR-0012; their status lines record it, and no story starts before
then. F13.2 needs S13.1.1. F13.3 needs F13.2. Downstream,
[S11.1.1](../E11-package-docs/F11.1-checks-learn-package-sites.md) needs
S13.1.1, and [S11.4.2](../E11-package-docs/F11.4-cross-repository-rule.md) needs
S13.3.1, so that kiln starts owning the `_structure.md` files only once they
carry the new rules.

**Goldens first.** While `tests/fixtures/golden/` is in git, a template change
starts in the golden it reproduces
([render-matrix policy](../../E1-E10/E4-generator/F4.4-render-matrix.md#template-review-policy)).
S13.1.1 and S13.3.1 change all three goldens before any template.

**Build order.** E13 is built before E11's F11.1–F11.3, and so before F4.4.

## Features

**Out of scope.** Moving pykit and ngkit onto the model. Each repository does
that in its own specs ([ADR-0009](../../../../adr/ADR-0009.md)), once it adopts
kiln. Assembling native reference sites for Node and Java repositories (see
[design](design.md#one-site-per-repository)).

## Acceptance

E13 is done when every feature's acceptance block passes. This block re-proves
the epic end to end afterwards.

```bash
set -euo pipefail
cd rn-forge/kiln
absent() { local rc=0; rg -q --hidden --glob '!.git' "$@" </dev/null || rc=$?; [ "$rc" -eq 1 ]; }
absent -e 'docs-nav|docs:nav|docs_nav|nav block' --glob '!docs/specs/**' --glob '!docs/plans/**' \
  --glob '!adr-refactor.md' --glob '!tests/modules/core/checks/test_generated.py' .
absent -F 'generated nav' --glob '*.json' .rn-forge tests/fixtures/golden
uv run kiln doctor .
task validate
for g in python-app python-tool python-lib; do
  (cd "tests/fixtures/golden/$g" && task validate)
done
s=$(mktemp -d)
uv run kiln new "$s/tool" --archetype python-tool --docs mkdocs --yes </dev/null
(cd "$s/tool" && uv sync && task validate)
```

**Acceptance as run (2026-10-23), after F13.4.** The goldens have left git
([S4.4.9](../../E1-E10/E4-generator/F4.4-render-matrix.md#s449-the-goldens-leave-the-repository)),
so the block's golden loop and its `tests/fixtures/golden` path no longer apply.
The rendered cells stand in for them, and for the fresh `kiln new`:

- Both `absent` checks pass, with `.goldens/` excluded and the second one over
  `.rn-forge` only.
- `task validate` passes, `kiln doctor .` included.
- `task self:golden:render`, then `kiln doctor .` in each of the five cells,
  with the working tree's kiln: all pass. `task self:golden:validate` fails in
  every cell with `the derived nav is stale`, because each cell pins
  `kiln@feature/v1` from GitHub, and the remote does not have S13.4.1 yet. Run
  it again after the push.
