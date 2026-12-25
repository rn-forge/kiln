# E3 — Realign the goldens and the canon with pykit

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-09-15 |
| **Closed Date** | 2026-09-15 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F3.1 — Port `golden/python-app` and `golden/python-tool` to the Part E API](F3.1-goldens-on-part-e-api.md) | Closed | release-1 | 3 Closed |
| [F3.2 — Branch pins during pykit stabilization](F3.2-branch-pins.md) | Closed | release-1 | 2 Closed |
| [F3.3 — Make `golden/python-tool` a tool](F3.3-python-tool-is-a-tool.md) | Closed | release-1 | 2 Closed |
| [F3.4 — The canon catches up](F3.4-canon-catches-up.md) | Closed | release-1 | 4 Closed |

<!-- END derived features -->

Release: [release-1](../../../../releases/R1-R10/release-1/index.md) · Phase:
C.4 · Estimate: 3 days

Repo `rn-forge/kiln`, branch `feature/v1`. The hand-authored goldens are the
reference [E4](../E4-generator/index.md) writes templates from
([F4.4](../E4-generator/F4.4-render-matrix.md)), so they must match pykit as it
is, not as it was. F3.2 and S3.4.1 can start now. F3.1 follows F3.2, and F3.3
follows F3.1 and pykit's lifecycle work. S3.4.4 waits on E4's checks-shape
decision (S4.1.4), which is a decision only and waits on nothing in E3.

## Shared CLI design

The goldens consume pykit's shared CLI implementation instead of generating
copies of app construction, flag plumbing and exit handling.
`CliApp.from_config` builds the app from its declaration; repository code
supplies command functions. The console script targets the app object directly,
with no handwritten `main()`. [F3.1](F3.1-goldens-on-part-e-api.md) proves this
integration against pykit's Part E API.

pykit owns this library design and its package boundaries: commons supplies
process-wide console and logging facilities; cli supplies the Typer layer;
tooling supplies generation and lifecycle mechanisms. kiln seeds the declaration
and dependency wiring, but does not own pykit's internal dependency graph.
Applications may use the library primitives directly when a declarative surface
does not fit. Generating copies would require a fix in every consumer;
implementing an application framework in kiln would couple runtime applications
to their repository generator.

## Features

The instruction-file split (the old C.3 step 4, D57) is the one piece already
done.

## Starting state (verified 2026-09-12)

What is true on disk that the older ADRs and the reference do not say. Verify
with `git status` before acting; it goes stale.

- **The goldens are behind pykit.** `golden/python-app` and `golden/python-tool`
  still import `rn_forge.cli.declare` (deleted in pykit Part E) and
  `from rn_forge.cli import console` (moved to `rn_forge.commons`), and still
  define `main()`. Their `uv.lock` pins an older `feature/upgrade` commit,
  which is the only reason they still pass. The same stale names appear in
  their `README.md`, `docs/architecture/repository-shape.md`,
  `docs/adr/ADR-0001.md` and `config.toml` comments.
- **`golden/python-lib`'s two packages pin `rn-forge-commons-v0.2.2`**, a tag
  from before the layer split; the other goldens pin `@feature/upgrade`.
- **`docs/reference/standard-repo.md`'s dependency-set table omits
  `rn-forge-web`** beneath django and fastapi, and its ownership table still
  lists `scripts/**` as generated.
- **pykit gained `rn-forge-web`** (framework-free inbound HTTP primitives,
  depends on commons only) and is building **`rn-forge-fastapi`** over it.
  `rn-forge-django` does not depend on web yet; pykit's django plan aligns it.
- kiln itself has no generator source (`src/rn_forge/kiln/` is an empty package)
  and still carries a hand-copied `scripts/**`.

| Repo | Branch | State (2026-09-12) |
| -- | -- | -- |
| `rn-forge/kiln` | `feature/v1` | three hand-authored goldens; kiln's own config is `python-tool` |
| `rn-forge/pykit` | `feature/upgrade` | commons, cli, tooling, web, django; fastapi in progress. Executable form: `docs/plans/commons-upgrade-plan.md`, `web-library-plan.md`, `fastapi-library-plan.md`, indexed by `docs/plans/README.md` |

## Acceptance

E3 is done when every feature's acceptance block passes. This block re-proves
the epic as a whole afterwards.

```bash
set -euo pipefail
absent() { local rc=0; rg -q --hidden --glob '!.git' "$@" || rc=$?; [ "$rc" -eq 1 ]; }
cd rn-forge/kiln
task self:golden:render
G=.goldens/working
absent 'rn_forge\.cli\.declare|build_app|from rn_forge\.cli import console' "$G"      # F3.1
absent 'def main' "$G/python-app/src" "$G/python-tool/src"                            # F3.1, S4.5.12
absent 'rn-forge-commons-v0\.2\.2' "$G"                                               # F3.2
task self:golden:validate                                                             # every cell
(cd "$G/python-tool" && uv run python-tool doctor)                                    # F3.3
(cd "$G/python-tool" && uv run python-tool --json status) | jq -e '.version'          # F3.3
absent 'RNF_HOME|lifecycle' "$G/python-app" --glob '!.rn-forge'                                          # F3.3
rg -q 'rn-forge-web' docs/reference/standard-repo.md                                  # F3.4
task lint                                                                             # F3.4
```

*Updated 2026-11-03 (S7.2.1):* `lifecycle` is now a key in kiln's own
`.rn-forge/kiln/config.toml` (`lifecycle = false`), so the check skips
`.rn-forge`. The app code is what F3.3 meant.

*Updated 2026-11-03 (S7.2.1):* the hand-authored goldens under
`tests/fixtures/golden` left git in
[S4.4.9](../E4-generator/F4.4-render-matrix.md#s449-the-goldens-leave-the-repository),
so the block re-proves E3 on the rendered cells under `.goldens/working`, whose
tool script is `python-tool`. The features' own blocks (F3.1–F3.4) name the
retired fixtures and are kept as the record of their close.

Run on 2026-09-15 against `feature/v1`: every feature block passes (F3.1, F3.2,
F3.3, F3.4) and this block passes after them. Two things it caught and that were
fixed rather than waived: S3.3.2's normalized diff carried a `TemplateEngine`
render, an `$RNF_HOME` docstring aside and a dropped shared CLI design sentence,
none on the approved list; and `scripts/standards/check_rn_forge_deps.py`
illustrated a pin with the pre-layer-split `rn-forge-commons-v0.2.2` tag, which
the F3.2 line reads as a stale pin — the example now shows the branch pin F3.2
specifies, in kiln and in all three goldens, with `state.json` re-seeded for
each.
