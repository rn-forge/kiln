# Upgrading a repository

For a repository kiln generated: move it to a newer kiln and apply that kiln's
standard. kiln's own repository has no `task kiln:upgrade` and no
`task kiln:pin`.

1. Start from a clean tree: commit or stash, untracked files too, or the upgrade
   is refused (`upgrade.dirty`).

1. Run `task kiln:upgrade -- <ref>`, where `<ref>` is a branch, a tag or a full
   commit SHA. Without one it follows the branch recorded as `track`. It moves
   the pin, applies, then runs `task setup`, `task format` and
   `task validate`.

1. Review the diff and commit it.

## When it fails

The previous pin, files and locks are restored. The message names what is still
changed, and gives the command that puts tracked files back.

`task kiln:upgrade FORCE=1 -- <ref>` keeps an upgrade whose gate failed, to fix
by hand.

## Moving only the pin

`task kiln:pin -- <ref>` moves the pin and applies, with no gate and no restore.

The rules for dependencies are in
[section 3 of the standard](../reference/standard-repo.md#3-the-dependency-set).
