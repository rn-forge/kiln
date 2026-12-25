# Changelog

## [Unreleased]

- The first recorded change to kiln's rendered output: every golden snapshot
  cell is new since `main`.
- `state.json` records `migrations` and `kiln_ref`, and no longer
  `kiln_version`.
- `[ci] doctor_full` defaults to `every-run`: CI runs `kiln doctor --full` on
  every run unless a repository sets `default-branch`.
- Generated headers no longer name a kiln version, so every generated file
  changes once. Pinning a release tag writes its commit as `[kiln] ref` and
  the tag as `[kiln] track`, and `kiln doctor` names the release.
- A failed `kiln apply`, a blocked or declined one included, puts back the files
  and folders its migrations changed, and no longer reverts other changes
  under `docs/`.
