# Changelog

## [Unreleased]

- The first recorded change to kiln's rendered output: every golden snapshot
  cell is new since `main`.
- `state.json` records `migrations` and `kiln_ref`, and no longer
  `kiln_version`.
- `[ci] doctor_full` defaults to `every-run`: CI runs `kiln doctor --full` on
  every run unless a repository sets `default-branch`.
