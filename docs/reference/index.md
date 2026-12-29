# Reference

Come here to look something up: what a rule says exactly, what a command does,
or what a configuration key accepts. To learn how kiln works, start with
[the architecture pages](../architecture/index.md). To get something done,
follow [a runbook](../runbooks/index.md).

- **[The standard repository](standard-repo.md)** holds the rules every
  repository kiln generates must meet. Look here for the `task` commands,
  which files kiln owns, what each check in `task validate` protects, and
  [every key of `config.toml`](standard-repo.md#9-configuration). Your own
  repository has a copy cut to its kind, `.rn-forge/kiln/standard.md`.
- **[kiln-devops subcommands](kiln-devops.md)** describes the program CI calls
  to decide what to test and release. Look here when CI selected packages you
  did not expect, or when a step failed with a message from `kiln-devops`.
- **[Python API](python-api.md)** is generated from the docstrings in kiln's
  code. It is for people who work on kiln. You do not need it to use kiln.

How to install kiln and run it for the first time is in the repository's
`README.md`.
