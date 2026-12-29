# Python API

kiln is a program you run, not a library you import. You use it through the
`kiln` command and the `task` commands it generates, and your own code never
depends on it ([ADR-0017](../adr/ADR-0017.md)). The rules it follows are in
[the standard repository](standard-repo.md), and the subcommands CI uses are in
[kiln-devops subcommands](kiln-devops.md).

This page is for someone who works on kiln itself. The docs build writes the
part below from the docstrings of the package `rn_forge.kiln`, so it always
matches the code. [The generator](../architecture/generator.md) explains how the
code is put together.

::: rn_forge.kiln
