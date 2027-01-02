# Releasing — this repository's steps

Read this page when you release kiln itself. The general steps are in
[releasing.md](releasing.md), which kiln writes for every repository that
releases. This page adds what only kiln's own release needs. Check it before you
start those steps.

Today there is one addition, for a release that removes a migration. When you
have followed it, you know that no *adopter*, a repository that uses kiln, still
needs the code you delete.

## Before the release

### Removing a migration

Skip this section unless the release removes a migration. A *migration* is a
piece of code that converts a repository left by an older kiln into the layout
today's kiln expects. It is temporary, but an adopter that has not run it still
has the old layout, and removing it too early can do damage there.

For example, kiln once owned all of `.importlinter` and now owns only a block of
it. An older adopter's `.rn-forge/kiln/state.json`, the record of what kiln
wrote, still lists the whole file. The `block_entries` migration drops that
line. Without it, kiln would see a file it once wrote and no longer writes, and
would plan to delete it, with your part inside.

So remove a migration only when every adopter has taken it. The proof is in each
adopter's `state.json`, where `kiln apply`, `kiln upgrade` and `kiln new` record
the migration's ID. The ID is the name of its module under
`src/rn_forge/kiln/migrations/`, such as `block_entries`.

1. Get the list of adopters from kiln's owner, who
   [keeps it outside this repository](../specs/epics/E31-E40/E38-commands-and-upgrade/F38.10-retiring-the-migrations.md#design).
   For each one, print the IDs its default branch lists:

    ```bash
    gh api 'repos/<owner>/<repo>/contents/.rn-forge/kiln/state.json' \
        --jq '.content | @base64d | fromjson | .metadata.migrations // [] | .[]'
    ```

    If the repository has no remote, read it from a checkout. Read its default
    branch and not the working tree, because an upgrade that is not merged does
    not count:

    ```bash
    git -C <checkout> show <default-branch>:.rn-forge/kiln/state.json |
        jq -r '.metadata.migrations // [] | .[]'
    ```

    | You see | It means | Do this |
    | -- | -- | -- |
    | The ID, among others | The adopter has taken the migration | Nothing more |
    | Other IDs, or nothing at all | It has not run a kiln that records this ID | Step 2 |
    | A 404 from `gh`, or another error | You could not read the file, so count the adopter as not listing the ID. The name may be wrong, your login may lack access, or the default branch may have no `state.json` | Correct the name, or ask the owner for access or a checkout, and read it again. Until you can, leave the migration in |

1. In each adopter that does not list the ID, run `task kiln:upgrade`. If its
   `[kiln]` table has no `track`, the branch an upgrade follows, name the kiln
   you want with `task kiln:upgrade -- <ref>`. Merge the upgrade and read the
   list again.

1. For `legacy_tree` only, also check each machine that runs kiln. This
   migration looks for a folder left by the tool that kiln replaced, and one
   of the places it looks is `$RNF_HOME/kiln/`, which no `state.json` shows.
   `$RNF_HOME` is where the rn-forge tools are installed, `~/.rn-forge` unless
   you set it. On each machine, run:

    ```bash
    ls "${RNF_HOME:-$HOME/.rn-forge}/kiln"
    grep schema_version "${RNF_HOME:-$HOME/.rn-forge}"/kiln/{config.toml,state.json}
    ```

    If the folder is missing or empty, or `grep` prints a `schema_version` line,
    there is nothing to do. If the folder has files and `grep` prints no such
    line, it is the old one. Today kiln stops there with a `legacy.kiln-state`
    error and writes nothing. The owner of the machine has to remove the folder
    before you remove the migration.

1. Once every adopter lists the ID, delete the module, its entry in
   `migrations/runner.py` or `migrations/conversions.py`, and its test. Leave
   the ID in each `state.json` that recorded it. To check that nothing is
   left, run `git grep -n <id> -- src tests`, which should print nothing, and
   `task validate`, which should exit 0.

If any adopter still does not list the ID, leave the migration in.
