# An expected error while creating a `node-lib`

[Back to the ideas](index.md)

When you run `kiln new --archetype node-lib`, one of its steps,
`nx g @nx/angular:application`, logs exit code `1` with
`ERR_PNPM_IGNORED_BUILDS`. pnpm 12.15 does not run the build scripts of
`@parcel/watcher`, `esbuild`, `lmdb` and `msgpackr-extract` until someone allows
them.

kiln expects this. It then allows the four in `pnpm-workspace.yaml` and installs
again, and the finished repository passes its own checks. Listing the four
packages under `onlyBuiltDependencies` before that step would keep the log
quiet.
