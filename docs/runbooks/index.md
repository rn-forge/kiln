# Runbooks

- [Creating a repository](creating-a-repo.md) — choosing an archetype, wiring in
  what is genuinely repo-specific, and what to check before the first push.
- [Cutting a repository over to kiln](cutover.md) — the one-time move of a
  repository with a pre-kiln lineage: build a reference, overlay it, the diff,
  a verdict for what is lost.
- [Upgrading a repository](upgrading-a-repo.md) — moving a repository kiln
  generated to a newer kiln, and what a failed upgrade leaves behind.
- [Recovering from drift](recovering-from-drift.md) — a generated file was
  edited: find the change, then drop it or move it into kiln.
- [Releasing](releasing.md) — cutting a release, and what to do when one fails.
- [Releasing, this repository's steps](releasing-repo.md) — the steps kiln does
  not know.
