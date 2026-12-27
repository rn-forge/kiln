# Recovering from drift

`task lint` reports:

```text
Taskfile.yml: managed artifact has drifted from the committed state
```

Someone edited a file kiln owns. There are exactly two right answers, and
choosing between them is the judgement this runbook exists for.

## 1. Find out what changed

```bash
git diff -- Taskfile.yml
task kiln:diff -- Taskfile.yml
```

`git diff` shows the edit. `task kiln:diff` shows the edit *against a fresh
render*, which also tells you whether kiln itself would now produce something
different.

## 2. Decide

- **The edit was a mistake, or a local hack.**
  `task kiln:apply -- --force Taskfile.yml` restores the rendered bytes.
  Without `--force`, `task kiln:apply` asks first on a terminal, and otherwise
  refuses. `-- --force-all` approves every file. The edited file is kept under
  `.rn-forge/kiln/backups/`.
- **The edit is right and the standard is wrong.** Then the change belongs in
  kiln, not here: change the template in `rn-forge/kiln`, then take that kiln
  with `task kiln:upgrade -- <ref>`
  ([Upgrading a repository](upgrading-a-repo.md)).

Never leave the third option — the edit in place, the state stale — in a branch
you intend to merge. CI is checking the committed baseline, not your intent.

## 3. If the drift is config, not content

A `config.toml` edit shows up as drift in every file the option touches. Run
`task kiln:apply` and review the whole diff at once.
