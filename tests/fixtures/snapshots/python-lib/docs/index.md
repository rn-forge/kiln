# python-lib

> **Replace this box.** Say in two sentences what this repository is for and who
> these pages are for, because a reader may arrive here from a search. The
> longer case for using it belongs in `README.md`. A made-up weather project
> might write: *Raincheck warns people about rain before they leave home. These
> pages are for the people who build it and the people who run it.*

## Where to look

- [Architecture](architecture/index.md): how the repository is put together, and
  how it works today.
- [Guides](guides/index.md): how to use it, and how to work on it.
- [Runbooks](runbooks/index.md): what to do, step by step, when a job needs your
  judgement or something has gone wrong.
- [Releases](releases/index.md): what shipped, and when.
- [Specs](specs/index.md): the work that is planned, under way and done.
- [Decisions](adr/index.md): why things are the way they are.

Each package also has its own docs, with its guides and its Python API, under
**Packages** in the navigation.

## If this repository is new

Most of these pages are waiting for you to write them. Each one says what it is
for, with an example. A useful order is:

1. The box at the top of this page, and the ones in the repository's
   `README.md`.
1. [The first piece of work](specs/index.md#adding-the-first-piece-of-work), so
   that others can see what you are building.
1. [The first decision](adr/index.md), when you choose between real
   alternatives.
1. [The architecture](architecture/index.md), once there is something to
   describe.

Delete this section when you are done.

## Where these pages come from

kiln, a tool that sets up repositories to one standard, created these pages.
Most are yours to change. A page, or part of one, that kiln still looks after
says so where it starts, and
[Development](guides/development.md#files-that-kiln-writes) says how to change
one of those. The standard itself is in `.rn-forge/kiln/standard.md`, at the
root of the repository. The reasons behind it are recorded in kiln's own
repository.
