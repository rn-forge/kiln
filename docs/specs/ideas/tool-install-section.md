# An install section in a tool's README

[Back to the ideas](index.md)

A command-line tool made with kiln starts with a README that does not say how to
install it. The starter README (`modules/instructions/templates/README.md.j2`)
could have an `## Install` section with two commands, filled in from
`repository.owner` and `repository.name`:

```bash
uvx --from git+https://github.com/<owner>/<name> <name> self install
source "$HOME/.rn-forge/env.sh"
```

This is the one way to install a tool built on `rn-forge-tooling`, the shared
library behind these tools. All the logic stays in that library, and kiln would
only print the lines.

kiln writes the README once and then leaves it to the repository, so only new
repositories would get the section. Existing tools add it by hand.

**Rejected:** a shared `bootstrap.sh`. macsetup has one because it must install
Homebrew and uv on a new Mac. Any other tool needs only uv.
