# Recovering from drift

Use this page when `task lint` or CI fails with a line like this:

```text
✗ Taskfile.yml: [artifact.drift] managed artifact has drifted from the committed state …
```

It means that someone edited a file that kiln owns, or kiln's *block* in a file
that is otherwise yours: the lines between a `BEGIN` and an `END` marker. kiln
calls that *drift*. At the end of this page the file is back to what kiln
writes. The edit is dropped, or made in a setting where it lasts, or waiting for
a change to kiln itself.

Other messages have a shorter answer:

| You see | Do this |
| -- | -- |
| `managed artifact is missing` | Someone deleted the file. Follow this page; restoring it takes the same approval |
| `would be update by a fresh render`, or `delete` | The configuration changed: go to [step 3](#3-if-the-drift-is-config-not-content) |
| `the derived nav is stale` | A page was added, moved or removed. Run `task docs:generate` |

## 1. Find out what changed

```bash
git diff HEAD -- Taskfile.yml
task kiln:diff -- Taskfile.yml
```

`git diff HEAD` shows the edit, staged or not. If it shows nothing, the edit is
already committed, and `git log -p -- Taskfile.yml` shows who made it and why.

`task kiln:diff` compares the file with what kiln would write today. Lines with
`-` are in your file, and lines with `+` are what kiln would write. It exits
with an error when there is a difference, which is expected here. If it shows
more than the edit, kiln itself would now write something different, usually
because the configuration changed too. Restoring the file then applies that
change as well, to every file it touches. See which ones first; this writes
nothing:

```bash
task kiln:apply -- --dry-run --force Taskfile.yml
```

If a file marked `update`, `create` or `delete` surprises you, correct
`config.toml` before you go on.

## 2. Decide

**The edit was a mistake, or a local hack.** Put the file back:

```bash
task kiln:apply -- --force Taskfile.yml
```

You should see `Taskfile.yml managed drift`, which here means that kiln
overwrote the drifted file. The whole edited file is now in the newest folder
under `.rn-forge/kiln/backups/`, at the same path. That copy is only on your
machine, and kiln keeps the 10 newest folders.

In a file that has only a kiln block, such as `AGENTS.md`, `--force` replaces
the block and leaves your own lines alone.

If you see `Refusing to apply: … unapproved change(s)`, other files were edited
or deleted too, and kiln has written nothing. **Look at each file it names, as
in [step 1](#1-find-out-what-changed), before you approve it**, because
approving one discards its edit. The message ends with one command that names
every such file after `--force`. `-- --force-all` approves every file at once,
including any you have not looked at.

Without `--force`, `task kiln:apply` asks about each file on a terminal: `y`
overwrites it, `n` leaves it and `d` shows the difference first. `a` overwrites
this one and all the rest without asking again. Without a terminal it refuses.

**The edit is right, and the repository needs it.** Save it first, outside the
repository, because restoring the file removes it:

```bash
cp Taskfile.yml ../Taskfile.edited.yml
```

Then make the change where kiln will keep it:

- If only this repository needs it, look for a key in
  `.rn-forge/kiln/config.toml` first, such as `[tasks.extra_refs]` or
  `[tasks.command_overrides]`
  ([wiring in what is this repository's](creating-a-repo.md#3-wire-in-what-is-genuinely-this-repos)).
  Set it, then restore the file as above. The same apply writes your change.
- If the standard is wrong for every repository, change the template in
  `rn-forge/kiln`. Here, restore the file and commit that, because an upgrade
  refuses an edited generated file and any uncommitted change. **This
  repository then goes without the edit until you upgrade.** Once kiln has the
  change, take the new kiln with `task kiln:upgrade -- <ref>`
  ([Upgrading a repository](upgrading-a-repo.md)).

Then run `task lint`. It should pass. Commit the restored file, and
`config.toml` if you changed it.

Never leave the edit in place in a branch you intend to merge. CI compares the
file with the committed record of what kiln wrote, `.rn-forge/kiln/state.json`,
and not with what you meant, so it keeps failing.

## 3. If the drift is config, not content

When someone edits `.rn-forge/kiln/config.toml` and does not apply it, every
file the option touches is out of date. A plain `task lint` passes, because the
files still match kiln's record. CI fails, because it also renders the files
again and compares. To see what CI sees:

```bash
task kiln:doctor KILN_DOCTOR_FULL=1
```

You should see one line for each file, such as
`would be update by a fresh render`. The word after `be` is what an apply will
do to the file, and it can be `delete`: turning Sonar off, for example, deletes
its workflow. Look before you apply:

```bash
task kiln:apply -- --dry-run
task kiln:diff
```

The first writes nothing and marks each file `update`, `create`, `delete` or
`unchanged`. The second shows the changes to the text, including the files and
blocks that would be removed. If any of it surprises you, correct `config.toml`
instead of applying. Otherwise:

```bash
task kiln:apply
git status --short
git diff
```

`git status` also lists new files, which `git diff` does not show. The check
above should now pass. Commit all of these files together with `config.toml`. If
the apply is refused, one of the files was also edited by hand: go back to
[step 1](#1-find-out-what-changed).
