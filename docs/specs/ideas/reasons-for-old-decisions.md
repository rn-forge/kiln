# Reasons for old decisions

[Back to the ideas](index.md)

Some decisions have no recorded reason, so someone who wonders why kiln does a
thing cannot find out, or judge whether the reason still holds. The owner could
revisit them and add the reasons they remember. Until then the pages stay
silent, and nobody guesses a reason.

- [ADR-0011](../../adr/ADR-0011.md): why Azure DevOps over other trackers.
- [ADR-0012](../../adr/ADR-0012.md): why each language keeps its own API
  reference tool.
- [ADR-0020](../../adr/ADR-0020.md): why kiln writes no starter body in
  `AGENTS.md`.
- [ADR-0015](../../adr/ADR-0015.md): why `independent` was added.
- [ADR-0002](../../adr/ADR-0002.md): anything behind pyright over mypy beyond
  "no gain".
- [The rn-forge workspace](../../architecture/workspace.md): why functions are
  placed by signature.
- Why only `commons`, `cli` and `tooling` may be a tool's build dependencies.
- Why `nx fix-ci` is called directly.
- Why there is no deploy key or personal access token.
- Why worktrees go under `kiln-wt/`.
- Why CI validates only four archetypes.
- Why an ADR's limit is 450 words.
