# kiln

Every repository needs the same things around its code: a task runner, CI
workflows, linters and a docs site. Set up by hand, each copy soon changes in
its own way. kiln generates a repository with all of that in place, to one
standard. Later it checks that the files it owns still match what it wrote, and
it updates them when you move to a newer kiln. The code you write stays yours.

## Try kiln

You need `uv` and `task`. The README has
[one command that creates a repository](https://github.com/rn-forge/kiln/blob/feature/v1/README.md#get-kiln)
without installing kiln. Run it in a scratch folder to see what you get, or
follow [Using kiln](guides/using-kiln.md), which takes one repository from that
command to its first upgrade. Before you create one to keep, read
[Creating a repository](runbooks/creating-a-repo.md). It helps you choose an
*archetype*, the kind of repository you want, and says what to do when none
fits.

## Look after a repository that uses kiln

Some files in your repository, and marked parts of a few others, belong to kiln.
kiln writes them again whenever it runs, so an edit made there by hand would be
lost. Such an edit is called *drift*, and it makes `task lint` fail. You change
those files through `.rn-forge/kiln/config.toml` instead.

- [Using kiln](guides/using-kiln.md) shows a changed setting, a recovered file
  and an upgrade on one example repository.
- [Configuration](reference/standard-repo.md#9-configuration) lists the settings
  you can change.
- [Recovering from drift](runbooks/recovering-from-drift.md) is for when someone
  has edited a file that kiln owns.
- [Upgrading a repository](runbooks/upgrading-a-repo.md) moves you to a newer
  kiln.
- [Releasing](runbooks/releasing.md) covers publishing a version of your
  repository, and what to do when that fails.

If your repository does not use kiln yet,
[Cutting a repository over to kiln](runbooks/cutover.md) says how to move it.

## Understand kiln

Start with [the generator](architecture/generator.md), which explains how kiln
turns your settings into files and tells its own files from yours. Then go where
your question leads:

- [The standard repository](reference/standard-repo.md) has the exact rules: the
  commands, who owns each file, the dependencies, the checks, the shape of CI
  and the configuration.
- [Decisions](adr/index.md) says why the rules are what they are, and what else
  was considered.
- [The rn-forge workspace](architecture/workspace.md) shows the other
  repositories around kiln, such as the shared libraries, what each one owns
  and how they depend on each other.
- [kiln's words](guides/terms.md) explains the terms that kiln uses in its own
  way.

## Work on kiln

[Development](guides/development.md) covers working in kiln's own repository.
[The specs](specs/index.md) show what is planned, being built and finished, and
which release each piece belongs to. Read [Writing docs](guides/writing-docs.md)
before you change a page.

## What each area is for

Each area has its own tab on the site.

| Area | Holds |
| -- | -- |
| [Architecture](architecture/index.md) | how the system works today |
| [Guides](guides/index.md) | how to use and develop kiln |
| [Runbooks](runbooks/index.md) | step-by-step procedures for a job or a problem, with the decisions you make on the way |
| [Reference](reference/index.md) | the exact rules of the standard, the commands of `kiln-devops`, the program CI uses, and the generated API reference |
| [Releases](releases/index.md) | what ships when, by feature |
| [Specs](specs/index.md) | work: epics, features, stories, their design and open questions |
| [Decisions](adr/index.md) | choices between real alternatives |
