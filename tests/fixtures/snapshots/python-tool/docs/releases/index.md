# Releases

Nothing has shipped yet. Version `0.1.0` is only the starting point that the
repository was created with.

A release is a set of work that ships together. Its page tells the people who
use this repository what the release means for them, and the people building it
what is left to do.

Cut the first release page when there is work to put on it, not before. Create
`R1-R10/release-1/index.md` in this folder, from the template in
`docs/releases/_structure.md`. Then list it here, newest first, with its status:

```markdown
- [Release 1 — Warnings by text message](R1-R10/release-1/index.md) — planned
```

To put a feature on the release, link the release page in the `Iteration` row on
the feature's own page in [the specs](../specs/index.md), and run
`task docs:generate`.

Publishing a version is a separate job, and
[Releasing](../runbooks/releasing.md) takes you through it.
