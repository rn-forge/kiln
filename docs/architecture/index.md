# Architecture

These pages explain how kiln works today and why it is built that way. Each
answers one question, and they are in the order you are likely to ask them. If
kiln is new to you, read the first two and then go to the one you need.

1. **What is kiln, and what surrounds it?**
   [The rn-forge workspace](workspace.md) shows how kiln, the shared libraries
   and a generated repository relate, what each one owns, where new code
   belongs, and the order in which kiln renders files.
1. **How does kiln turn my choices into files?** [The generator](generator.md)
   follows a configuration through kiln's modules to the files it writes. It
   also explains how kiln avoids losing your edits, and how an existing
   repository moves onto kiln.
1. **What happens when I run a `task` command?** [Tasks](tasks.md) describes the
   commands every generated repository has, the files they live in, and how
   you add your own.
1. **Which tool formats this file?** [Formatting](formatting.md) names the
   formatter for each type of file, which files it sees and how to exclude
   one.
1. **What does CI do with my pull request?** [CI](ci.md) covers the jobs from a
   push to a release, the checks and how to switch them, and what differs
   between kinds of repository.
1. **How does a page reach the docs site?** [The docs model](docs-model.md)
   covers the site, its navigation, the pages that track work, and the
   instruction files for people and agents.

For the exact rules, see [the standard](../reference/standard-repo.md). For the
reasons behind a choice, see [the decisions](../adr/index.md). Unfamiliar words
are in [kiln's words](../guides/terms.md).
