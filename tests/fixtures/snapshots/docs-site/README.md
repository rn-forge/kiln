# docs-site

What this repository is, in a paragraph.

## Working here

- Run everything through `task`. `task validate` is the gate.
- A file whose first line says it was generated is owned by kiln: edit
  `.rn-forge/kiln/config.toml` and run `task kiln:apply`, never the file. The
  standard is [.rn-forge/kiln/standard.md](.rn-forge/kiln/standard.md).

## Conventions

- Markdown under `docs/`, built strict with MkDocs through `task docs:build`;
  there is no code to build or test.
