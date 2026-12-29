# Cutting a repository over to kiln

Use this page when you have a repository with a history from before kiln and
want to move it onto kiln without losing that history. The move is called a
*cutover*, and each repository goes through it once. At the end, the repository
has the files kiln would give a new one, with the settings and edits you decided
to keep. It still has its own code, docs, commits and tags, and it passes
`task validate`.

If the repository has no such history, you do not need a cutover. Build it again
with `kiln new`, as [creating a repository](creating-a-repo.md) describes.

## The whole move

kiln does not convert a repository in place ([ADR-0019](../adr/ADR-0019.md) says
why). Instead you let `kiln new` make a *reference*, a fresh repository
configured like yours. You lay its files over a branch of your repository, which
is the *overlay*, and review the result as one diff.

The diff shows you what the old files did that kiln's do not. You decide what
happens to each such loss: kiln learns to do it (*absorb*), you keep it through
one of kiln's settings (*extend*), or you let it go (*drop*). When kiln learns
something, it writes different files, so you build the reference again and lay
it over again. You repeat this until nothing is left to absorb.

```mermaid
flowchart TD
    reference["Step 1<br/>Build the reference with kiln new"] --> format["Step 2<br/>Reformat your own files, in a commit of their own"]
    format --> overlay["Steps 3 and 4<br/>Branch, and bring the reference's files over"]
    overlay --> verdicts["Steps 5 and 6<br/>Read the diff, and decide on each loss"]
    verdicts --> open{"Does kiln have<br/>to absorb anything?"}
    open -->|yes| absorb["Step 7<br/>Land those stories in kiln"]
    absorb --> rebuild["Step 8<br/>Rebuild the reference, reset the branch"]
    rebuild -->|repeat from step 4| overlay
    open -->|no| gate["Step 9<br/>Finish the hand edits, and pass the checks"]
    gate --> commit["Steps 10 and 11<br/>Commit in groups, and merge"]
```

Because you may lay the files over several times, write everything down as you
go. Before you start, open a *cutover story* in your repository's own specs. It
holds the `kiln new` config, every command, each difference you keep, the table
of verdicts and a record of each run, and it links to this page. Someone should
be able to rerun the whole cutover from the story alone. This page holds only
what is the same for every repository.

**Keep the story out of the checkout you overlay.** Steps 2 and 8 throw away
everything uncommitted there, and step 8 also takes the cutover branch back to
its start. A story or verdict table kept there would go too. Commit it on a
branch of its own, in a second checkout that `git worktree add` can make for
you.

How you treat a file depends on its *class*. The first four are
[the standard's kinds of ownership](../reference/standard-repo.md#2-one-owner-per-file-or-per-block):

| Class | Who owns the file |
| -- | -- |
| `managed` | kiln owns all of it |
| `block` | kiln owns the part between its two markers, and you own the rest |
| `seeded` | kiln wrote it once because it was missing, and it is yours |
| `scaffolded` | `kiln new` wrote it when it made the repository, and it is yours |
| `old-only` | Only your repository has it |

## Steps

1. **Build the reference.** Everything you bring over comes from here, so it has
   to be right first. Start with the config file, whose keys are in
   [the standard](../reference/standard-repo.md#9-configuration). Set
   `[kiln] ref` in it to the kiln you are moving to: a full commit SHA or a
   release tag, because kiln refuses a branch name there. Write its content
   out in your cutover story, and save a copy to pass to `--config`. Then,
   outside your repository, run that same kiln:

    ```bash
    uvx --from "rn-forge-kiln @ git+https://github.com/rn-forge/kiln@<ref>" \
        kiln new <dir> --archetype <archetype> --owner <owner> --config <file> --yes
    ```

    The archetype is the kind of repository, such as `python-lib`. If you need
    more than `kiln new` makes, such as a package from `kiln generate package`
    or a library from an Nx generator (a command that writes starter code), add
    it now and write the command in the story. Build with the toolchain
    versions your repository has (its Python, or its Nx and Angular) and the
    same generator choices. Otherwise differences between versions hide your
    own edits in the diff. For two worked cutovers, see the
    [examples](#examples).

    Run `task setup` and `task validate` in the reference. `task validate` must
    pass before you bring anything over. `kiln new` commits nothing, so commit
    the reference yourself: each run's record names that commit.

1. **Format first.** kiln's formatters will rewrap your Markdown, TOML and YAML.
   Do that once, in a commit of its own, or every overlay's diff will bury the
   real changes under reformatting. In your repository, start from the default
   branch, or from the release branch the cutover will merge to. The worktree
   must be clean, because this step throws uncommitted files away.

    1. Run `git switch -c feature/kiln-format`.
    1. Lay the reference's files over, temporarily. This gives you kiln's
       formatter configuration (`.editorconfig`, `.mdformat.toml`,
       `.taplo.toml`, `.yamlfmt.yaml`) and its `task format`. Do only the
       copying in step 4: the files of each class, the shared configuration
       files and `.rn-forge/kiln/`. Redo a hand edit only if `task setup`
       cannot install without it, and skip `task docs:generate`. Delete nothing.
    1. Save the output of `git status --porcelain --untracked-files=all` outside
       the repository. It lists every path of the overlay. Without the flag,
       git shows a new folder as one line.
    1. Run `task setup`, then `task format`.
    1. Keep only the reformatting of your own files. Those are the Markdown, TOML
       and YAML files that changed and are not on the list you saved. Write
       their diff to a patch outside the repository with
       `git diff -- <those paths>`, and check that the patch is not empty.
    1. Throw the overlay away. **This deletes every uncommitted change and every
       untracked file in this checkout, except files git ignores, and git
       cannot bring them back.** Check that the patch, the list and your
       cutover story are somewhere else, then run `git reset --hard` and
       `git clean -fd`.
    1. Apply the patch and commit it alone. The commit should change only `*.md`,
       `*.toml`, `*.yml` and `*.yaml` files, and only their layout.
    1. Run the checks your repository already had. If they pass, you can merge
       this commit ahead of the cutover, which leaves less to review later. If
       your old formatter disagrees with kiln's, do not merge it early. It then
       reaches the main line with the cutover, as that branch's first commit.

    You do this step again only if kiln's formatter configuration changes, or the
    formatter versions pinned in its lock do. Every later overlay starts from
    this same commit.

1. **Branch.** The cutover gets a branch of its own, on top of the formatting,
   so your history and tags stay as they are:

    ```bash
    git switch -c feature/kiln-cutover feature/kiln-format
    git rev-parse HEAD
    ```

    Write the commit that `git rev-parse` prints in the story. Step 10 compares
    against it.

1. **Bring the files over.** First find out what there is to bring. In the
   reference, run `task kiln:diff -- --old <old repo>`, giving the path of
   your repository's checkout. It runs `kiln diff --old` with the reference's
   own kiln, and writes nothing. You should see one line per file, with its
   class and one of these results, then a count for each class:

    | Result | Meaning |
    | -- | -- |
    | `same` | Both have the file, with the same bytes |
    | `differs` | Both have the file, with different bytes |
    | `reference-only` | Your repository lacks the file |
    | `old-only` | Only your repository has the file |

    The list leaves out `.rn-forge/kiln/`, kiln's own folder.

    Then treat each file by its class:

    - **`managed`**: copy it byte for byte with `cp`, because kiln reports any
      difference as *drift*, an edit to something it owns.
    - **`block`**: replace the part between kiln's `BEGIN` and `END` markers with
      the reference's, markers included, and leave your text outside it alone.
      `AGENTS.md` takes the reference's block this way. If your `CLAUDE.md`
      still has such a part, delete it with its markers.
    - **`seeded` or `scaffolded`, and you lack it**: add it.
    - **`seeded` or `scaffolded` configuration that you have**: start from the
      reference's copy, as the next paragraph explains.
    - **`old-only`**: leave it for step 5, where you decide what to delete.

    Configuration files that both sides have include `pyproject.toml`, `nx.json`,
    `package.json`, `tsconfig.base.json`, `pnpm-workspace.yaml`,
    `eslint.config.mjs` and `.mdformat.toml`. For each one marked `differs`,
    list your changes with `diff -u <reference>/<path> <old repo>/<path>`. Copy
    the reference's file over yours, then make your own changes again by hand.
    Name each hand edit in the cutover story, with the reason it stays. Drop a
    change that has no reason. If every repository would want it, it is one for
    kiln to absorb. The file then differs from the reference only by your
    edits, as if kiln had seeded it and you had edited it since.

    Never copy source, tests or docs content from the reference. Never copy a
    lockfile either. Keep yours, and `task setup` moves only what the merged
    manifest changed.

    Finish in this order:

    1. Copy `.rn-forge/kiln/`: `standard.md`, which is managed, then
       `config.toml` and `state.json`.
    1. Run `task docs:generate`, which needs that `config.toml`. You copied
       `mkdocs.yml` whole, like any managed file, but its `nav` is a *derived
       region*, a part kiln builds from your own pages. This fills it in. It
       accounts for about 150 lines of the first diff and needs no verdict.

    If you keep any other difference, make it a step in your cutover story too,
    or the next overlay will lose it.

1. **Read the diff file by file.** This is where you find what the repository
   would lose. Use `git diff` for changed files and `git status` for new and
   deleted ones. Every file you delete or replace is a row in the table of
   step 6.

    The `old-only` lines of step 4 show what you may need to delete. Most of them
    are your own source, tests and docs, and those stay. Delete a file when one
    of kiln's files or `task` commands does its job, such as an old workflow or
    a script that built what `task docs:generate` builds. If you are not sure,
    keep the file until you have a verdict for it.

    Delete the old CI workflow now, with `git rm .github/workflows/<old>.yml`,
    and any other workflow kiln replaces. It cannot stay beside kiln's
    `ci.yml`. Both are in the same *concurrency group*, a name GitHub uses to
    let only one run go at a time, so on a pull request one can cancel the
    other. The *ruleset*, GitHub's rules for what may merge, requires the
    `ci-ok` check. If `ci.yml` is the run that was cancelled, that check does
    not pass and you cannot merge.

1. **Record a verdict** for each behaviour the repository loses. Without this, a
   check or a release step can disappear although nobody decided that it
   should. Put a table with this header in your cutover story:

    | File | What is lost | Verdict | Where it went |
    | -- | -- | -- | -- |

    The verdict is one of these:

    - **absorb**: kiln should do it, so that every repository gets it. Write a
      kiln story.
    - **extend**: keep it in this repository through a setting kiln provides for
      that. In kiln's `config.toml` these are
      [`[ci.checks]`, `[[ci.jobs]]` and `[ci.hooks]`](../architecture/ci.md#hooks)
      for CI, and `[docs.mkdocs]` for `mkdocs.yml`. `docs/_areas.yml` changes
      the areas of the docs.
    - **drop**: let it go, and cite the decision that says so.

    For example, two rows of pykit's table came out like this:

    - pykit had service containers for its tests under
      `[tool.workspace-ci.postgres]` and `[tool.workspace-ci.redis]`. kiln does
      not read those keys and reports them as errors, so they became
      `[tool.workspace-ci.integration.<name>]`
      [service declarations](../architecture/ci.md#integration-services-as-data).
    - Its `broker-profile.yml` workflow was an absorb. It became an `integration`
      service of the `rn-forge-auth` package.

1. **Land the absorb stories** in kiln. They come before the next overlay so
   that the new reference already does what your repository needs. If there
   are none, go to step 9.

1. **Rebuild the reference and re-run the overlay.** Move `[kiln] ref` in your
   config to the kiln that has the absorbed work, and rebuild the reference as
   in step 1. First delete the old reference, and the `.staging/<name>/`
   folder beside it if a failed run left one, because `kiln new` refuses to
   run while either exists. Then take the cutover branch back to the formatted
   commit.

    **This throws the last overlay away.** You lose:

    - every uncommitted change in this checkout. git cannot bring these back.
    - every untracked file, except those that your repository's own `.gitignore`
      ignores. The reset brings that file back to how it was before the
      overlay. So files that only kiln's lines ignored, such as the built docs
      site, go too.
    - any commit you made on `feature/kiln-cutover`. `git switch -C` moves the
      branch back to `feature/kiln-format`, so those commits are no longer on
      it. Until git cleans them up, you can still find them with `git reflog`.
    - anything you already did for step 9, such as an Nx migration. You will do
      it again.

    So first check that the story is committed elsewhere and holds every hand
    edit. Then, on the cutover branch, run:

    ```bash
    git reset --hard
    git clean -fd
    git switch -C feature/kiln-cutover feature/kiln-format
    ```

    `git clean` leaves a folder that is itself a git repository. If `git status`
    still lists one, move it out.

    Repeat from step 4. Compared with the last run, you should see only the
    absorbed behaviour change and the new kiln commit in kiln's own files. If
    the repository needs a difference inside a managed file or a block, that is
    another absorb or extend row. Never edit the copy, because kiln would
    report the edit as drift.

    Record each run in the cutover story: the date, the kiln commit, the
    reference commit, and the exit status of the checks in step 9.

1. **Reconcile and gate.** The files are in place, but your own text may still
   describe the old setup. Do what your cutover story lists: make your text in
   `AGENTS.md` and `CLAUDE.md` agree with kiln's block, and change the
   commands in your docs to `task` verbs.

    For a `node-lib` only, bring its packages up to date before you run the
    checks. While `nx` is behind kiln's version, the `nx-version` check of
    `kiln doctor` fails.

    - Run `pnpm exec nx migrate <NX_VERSION>` and its migrations. The version is
      in `src/rn_forge/kiln/modules/node/angular.py`, in kiln's own repository.
    - Run `pnpm audit --prod --audit-level moderate`. Add pnpm overrides only for
      what is still vulnerable after the migration.
    - Make sure `prettier` is a dev dependency (`pnpm add -D prettier@~3.9.10`),
      then run `task format`.

    Then prove that the repository is what kiln would have made:

    - `task validate` exits 0.
    - `KILN_DOCTOR_FULL=1 task validate` exits 0. It also renders kiln's files
      afresh and compares them with yours.
    - `task kiln:apply` changes nothing.

    If kiln reports a difference in a managed file or a block, copy the
    reference's version again. If the repository needs the difference, give it
    a row in the table and go back to step 7.

1. **Commit in groups, docs first.** Do this only on the last run, since a rerun
   throws the overlay away. It is the last run when every check in step 9
   passed and no absorb row is open. The mechanical changes would hide the
   real ones in a single commit, so split it and let each diff be reviewed
   alone. Commit in this order:

    1. Docs, the biggest mechanical difference: the Markdown under `docs/`,
       `mkdocs.yml`, the docs configuration kiln brings, and the wrapping that
       `task format` gave them.
    1. kiln's managed files and configuration.
    1. Deletions.
    1. Manifests, lockfiles and source.
    1. Formatting of any other files.

    List the paths of each group in the cutover story and commit by explicit
    path, never with `git add -A`. To see the whole change, diff against the
    commit you wrote down in step 3 and never against `HEAD~N`. Only the last
    commit has to pass `task validate`. The others exist for review.

1. **Merge.** Push `feature/kiln-cutover` and open a pull request to the branch
   you started from in step 2. Check that it deletes the old CI workflow in
   the same change that adds `ci.yml`, for the reason in step 5. Merge once
   `ci-ok` passes and no absorb row is open.

    `ci.yml` runs only on a pull request to `main`. If you merge into a release
    branch, you see no `ci-ok` yet: rely on the checks of step 9, and look for
    `ci-ok` on the pull request that takes the release branch to `main`.

## Examples

A *spec board* is a repository's status page for its planned and finished work.
Each of these leads to that repository's cutover story, with its verdict tables
and runs:

- [pykit's spec board](https://github.com/rn-forge/pykit/blob/main/docs/specs/index.md)
- [ngkit's spec board](https://github.com/rn-forge/ngkit/blob/main/docs/specs/index.md)

kiln made a table of its own for its `mkdocs.yml`. It is in kiln's git history.
In a kiln checkout, run
`git show f6845e38^:docs/specs/epics/E11-E20/E16-init-adopts-by-overwrite/F16.2-kiln-owns-mkdocs.md`
and look for S16.2.1.
