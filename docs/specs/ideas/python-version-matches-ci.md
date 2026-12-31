# Keep the repository's Python version in step with CI

[Back to the ideas](index.md)

The Python version of a repository is written in two places. kiln puts one in
the CI setup action and keeps it up to date. The other is `.python-version`,
which `uv` reads on your machine. kiln writes that file once, for a new
repository, and never looks at it again. When the two differ, CI can fail
although every check passes on your machine, and nothing says why.

A `docs-site` or `node-lib` repository is the one that breaks. Its root
`pyproject.toml` has no `requires-python`, the line that states which Python
versions it supports. `uv` then takes the range from the Python it runs on, and
writes it into `uv.lock`. CI runs another version, works out another range, and
refuses the lock file.

This happened in a `docs-site` repository on 2026-12-31. `.python-version` said
3.15 and CI used 3.14, so `task setup` stopped with:

```text
error: The lockfile at `uv.lock` needs to be updated, but `UV_LOCKED=1` was provided.
  cause: Python requirement changed from `>=3.15` to `>=3.14`
```

An older `pyproject.toml` with `requires-python = ">=3.14"` had hidden the
difference, until the line was removed together with the rest of the Python
settings that kiln no longer writes there.

It can happen without anyone's mistake too. When kiln raises its Python version,
`kiln upgrade` changes the CI and leaves `.python-version` and `uv.lock` as they
were. Every repository without `requires-python` would then fail in the same
way.

## Ways to solve it

- **A check in `task lint`** that compares `.python-version` with the version in
  CI, and says what to change. It finds the mistake before you push, but you
  still make the change by hand after each upgrade.
- **Write `requires-python` for these repositories too.** The range would no
  longer depend on the machine. The line belongs to a `[project]` table, which
  also needs a name and a version, and these repositories have no Python
  project to describe.
- **Let CI read `.python-version`.** There would be one version and nothing to
  compare. But the repository would then choose its Python, and kiln could no
  longer raise it for everyone.
- **Let kiln keep `.python-version` up to date,** and renew `uv.lock` when it
  changes. Upgrades would then work by themselves. A repository that wants
  another version would need a setting for it.

The check is the smallest, and it would have caught this case. It does not
settle what an upgrade should do.
