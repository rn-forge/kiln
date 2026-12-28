# Releasing — this repository's steps

[releasing.md](releasing.md) holds the generic steps; this page holds the steps
that are this repository's own.

## Before the release

### Removing a migration

Only when the release removes a migration. A migration is removed once every
adopter's `state.json` lists its ID, which is its module name under
`src/rn_forge/kiln/migrations/`. `kiln apply`, `kiln upgrade` and `kiln new`
record the IDs. For every adopting repository, print the IDs its default branch
lists:

```bash
gh api 'repos/<owner>/<repo>/contents/.rn-forge/kiln/state.json' \
    --jq '.content | @base64d | fromjson | .metadata.migrations // [] | .[]'
```

A repository with no remote can only be read from a checkout. Read its default
branch, not the working tree, because an upgrade that is not merged does not
count:

```bash
git -C <checkout> show <default-branch>:.rn-forge/kiln/state.json |
    jq -r '.metadata.migrations // [] | .[]'
```

- Remove the migration only if every one of them prints its ID. One that does
  not has not run a kiln that records it: run `task kiln:upgrade` there (name
  a ref when its pin has no `track`), merge, and read it again.
- A repository you cannot read counts as not listing the ID.
- `legacy_tree` also refuses an old tree under `$RNF_HOME/kiln/`, which no
  `state.json` shows: check each machine that runs kiln as well.
- To remove it, delete the module, its entry in `migrations/runner.py` or
  `migrations/conversions.py`, and its test. The ID stays in each `state.json`
  that recorded it.

## After the release

None yet.

## Setup that is specific to this repository

None yet.
