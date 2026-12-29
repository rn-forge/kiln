# The pnpm layout warning in CI

[Back to the ideas](index.md)

Every CI job in a `node-lib` sets up its tools with the generated
`.github/actions/setup`, and that step warns:

```text
Detected a pnpm v10 installation layout at PNPM_HOME … pnpm v11 expects bins in PNPM_HOME/bin
```

The cause is `pnpm/action-setup` v6.0.9, which kiln pins. It first installs pnpm
in an older layout, then switches to the version the repository asks for,
`pnpm@12.15.0`. Installs succeed, so nothing is broken today. Look at it again
when that pin moves, before the warning becomes an error.
