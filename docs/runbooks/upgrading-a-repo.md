# Upgrading a repository

Use this page to move a repository that kiln generated to a newer kiln, for a
fix or a new rule in the standard. For a repository that kiln did not generate,
see [cutting a repository over](cutover.md).

At the end the repository is *pinned* to the kiln you chose (the version it
records and runs), its generated files match that version, its checks have
passed, and you have committed the result. If the checks fail, kiln puts back
what it wrote, unless you pass `FORCE=1`. A few files of your own may stay
changed, because `task format` runs before the checks. kiln names them.

kiln's own repository runs its own source, so it has no `task kiln:upgrade` and
no `task kiln:pin`.

## Upgrade

1. **Read what changes for you**, in
   [the changelog](https://github.com/rn-forge/kiln/blob/feature/v1/CHANGELOG.md)
   and under
   [Breaking changes](../releases/R1-R10/release-1/index.md#breaking-changes)
   on the release page. If you have not upgraded for a long time, read that
   page from the top, because you may need two upgrades. A new rule can fail
   on code of yours that passed before.

1. **Start from a clean tree**, with no uncommitted changes and no untracked
   files. kiln refuses anything else, so that it can restore a failed upgrade.

    ```bash
    git status --short
    ```

    You should see nothing. Otherwise commit your work, or set it aside,
    untracked files included:

    ```bash
    git stash push --include-untracked
    ```

    `git stash pop` brings it back after you have committed the upgrade.

1. **Run the upgrade.**

    ```bash
    task kiln:upgrade -- <ref>
    ```

    The `<ref>` is the kiln you want: a branch, a tag or a full commit SHA. If
    you leave it out, kiln follows the branch or tag recorded as `[kiln] track`
    in `.rn-forge/kiln/config.toml`. A SHA records no `track`, so after pinning
    one you must name a ref the next time.

    Do not edit this repository until the upgrade finishes, and keep other
    sessions and agents from editing it too. If the upgrade fails, kiln puts
    back every file it wrote, so edits to those files are lost. kiln warns you
    of this before it changes anything.

    kiln moves the pin, applies that version's files, then runs `task setup`,
    `task format` and `task validate`. You should see `kiln ref <old> → <new>`,
    then one line for each generated file, where `update` marks a changed one,
    and then the checks. The command ends without an error.

    If your `.python-version` is older than the oldest Python kiln supports, the
    upgrade raises it and prints the old and the new version, and `task setup`
    updates `uv.lock` to match. If the file is missing, the upgrade writes it.
    It never changes a newer version.

    If nothing changed, you see
    `already up to date at <sha>; nothing to validate` and you are done. If it
    ends with an error, go to [When it fails](#when-it-fails).

1. **Review the changes and commit them.**

    ```bash
    git status --short
    git diff
    ```

    You should see the new `ref` in `.rn-forge/kiln/config.toml`, changes in
    `.rn-forge/kiln/state.json`, which is kiln's record of what it wrote, and
    the generated files that differ. `task format` may also have reformatted
    files of your own. An upgrade does not change which rn-forge versions you
    depend on. The rules for those are in
    [section 3 of the standard](../reference/standard-repo.md#3-the-dependency-set).

    If the upgrade raised `.python-version`, commit it and `uv.lock` with the
    rest. `requires-python` in `pyproject.toml` stays as it is, because it says
    what people who install your package may run, and raising it is your
    decision.

    The tree was clean when you started, so everything listed is from the
    upgrade:

    ```bash
    git add -A
    git commit -m "Upgrade kiln"
    ```

## When it fails

Find the message above the last `upgrade.target-failed` line, which only says
that the upgrade stopped.

| You see | What happened | Do this |
| -- | -- | -- |
| `upgrade.dirty` | The tree was not clean, so kiln changed nothing | Commit or stash, then run it again |
| `kiln.ref-unknown` | kiln has no branch or tag with that name, and nothing changed | Correct the ref |
| `kiln.track-missing` | You gave no ref and the repository records no `track`. Nothing changed | Name a ref |
| `Refusing to apply: … unapproved change(s)` | Someone edited or deleted a generated file. An upgrade never asks, so it put everything back | [Settle the edit](recovering-from-drift.md), commit, then run it again. The command in the message discards the edits, so look at each one first |
| `upgrade.failed: task … failed` | The new version was applied and then a check failed. kiln restored the previous pin, the files it wrote and the lock files (`uv.lock`, `pnpm-lock.yaml`) | Read on |

After `upgrade.failed`, the output above the message shows what the check found.
If the message says that the recovery `task setup` also failed, run `task setup`
again.

**First clear what is left over**, because the next upgrade needs a clean tree
too, with or without `FORCE=1`. The message names each file:

- `still changed` is usually a file of yours that `task format` rewrote. kiln
  leaves it alone in case someone else is working in it. Run `git diff`. Then
  commit the change, or run the `git … restore` command that kiln prints.
  **That command discards every uncommitted change in the files it names.**
- `still untracked` is a new file. Commit it, move it or delete it.

**Then fix the problem** in your own code, commit, and upgrade again.

**To fix it on the new version instead**, keep the upgrade:

```bash
task kiln:upgrade FORCE=1 -- <ref>
```

You should see `upgrade.kept`, and the command still ends with an error because
the check failed. Fix what it reported, run `task validate` until it passes,
then commit. `FORCE=1` keeps only an upgrade whose checks failed. It does not
overwrite an edited generated file.

**To give up on a kept upgrade** that you have not committed, set it aside and
reinstall what the old version used:

```bash
git stash push --include-untracked -m "kept upgrade"
task setup
```

This takes away everything uncommitted, including the fixes you made since. They
stay in the stash until you drop it.

## Moving only the pin

`task kiln:pin` applies another version without running the checks. Commit or
stash your work first. Unlike an upgrade it does not insist on a clean tree, so
its changes would mix with yours.

```bash
task kiln:pin -- <ref>
```

It takes the same refs. You should see `kiln ref <old> → <new>`, then the list
of files, and no error. Run `task validate` before you commit.

If the apply fails or kiln refuses it, you see `upgrade.pin-failed`. The pin is
back where it was, and the rest of `.rn-forge/kiln/config.toml` is as you left
it. Fix what the message above it names, then run the command again. Declining a
change when kiln asks is not a failure: the pin moves, and `task validate`
reports the file you kept.

## Rewriting your own docs (optional)

An upgrade changes only the pages kiln owns. Your README, decisions and specs
stay as you wrote them, even when the new kiln asks for a clearer style. No
check fails because of that, so you can leave them alone.

If you want them rewritten so that a newcomer can follow them, give the job to
an agent. Commit the upgrade first. Then ask the agent to run this in the
repository and follow what it prints. The `<ref>` is the one under `[kiln]` in
`.rn-forge/kiln/config.toml`, and kiln need not be installed:

```bash
uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@<ref>" \
  kiln prompt --name rewrite-docs
```

You should see a page that starts with
`# Rewriting a repository's own docs for human readers`. Printing it changes
nothing. If kiln has no prompt with that name, the `<ref>` is older than the
prompt. Upgrade the repository, then try again.

The agent rewrites three to five pages first and waits for your approval before
it goes on. It changes pages and no code. If the repository's own kiln is too
old to have the writing rules, the agent stops before it changes anything and
asks you to upgrade.
