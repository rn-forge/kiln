# The rn-forge workspace

A repository that kiln generates does not stand alone. Its files come from kiln,
and its Python or Angular code may use libraries that other repositories
publish. If you meet a class, a task file or a version range you did not write,
this page helps you tell where it came from and where a change to it belongs. It
ends with the order in which `kiln apply` renders those files.

Four kinds of repository are involved:

- **pykit** publishes the shared Python libraries, such as `rn-forge-commons`.
- **ngkit** publishes the shared Angular libraries, such as `@rn-forge/ng`.
- **kiln** generates repositories and checks that they keep to one standard. It
  is itself built on three of pykit's libraries.
- **A generated repository** is where you write your product. Its *archetype*,
  the kind of repository it is, decides which libraries it starts with.

```mermaid
flowchart TD
    pykit["pykit<br/>shared Python libraries"] -->|"commons, cli and tooling,<br/>from PyPI"| kiln["kiln<br/>the generator and the standard"]
    pykit -->|"the libraries a Python<br/>archetype needs, from PyPI"| repo["A generated repository<br/>your product"]
    ngkit["ngkit<br/>shared Angular libraries"] -->|"@rn-forge/ng, from npm,<br/>in an Angular web app"| repo
    kiln -.->|"files and checks"| repo
    kiln -.->|"files and checks"| pykit
    kiln -.->|"files and checks"| ngkit
```

A solid arrow is code that the receiver installs and imports. A dotted arrow is
kiln at work: it writes files into the repository and checks them, and nothing
imports it. pykit and ngkit are themselves generated repositories, with the
archetypes `python-lib` and `node-lib`. kiln's own repository is one too, a
`python-tool` that kiln generates.

Each generated repository names the exact kiln it uses, its *pin*, and runs that
kiln in an environment of its own. CI runs the same pinned kiln to check the
repository, and never to change it ([ADR-0006](../adr/ADR-0006.md)). It runs
`kiln doctor` every time, and `kiln doctor --full` where the workflow asks.

## Components

| Component | Kind | Owns |
| -- | -- | -- |
| `rn-forge-commons`, in pykit | library | Python that suits any program: data and files, integration protocols, console output (`AppConsole`), templates, local state and the engine that generates files |
| `rn-forge-cli`, in pykit | application library | the command line, built on Typer: `CliApp` (`from_config`, exit codes), `CliOptions` and the commands declared in a `[cli]` table |
| `rn-forge-tooling`, in pykit | library for developer tools | how a tool installs, upgrades and removes itself, and asks you to approve a change |
| `rn-forge-web`, in pykit | library | the format of HTTP requests and responses, for any web framework |
| `rn-forge-django` and `rn-forge-fastapi`, in pykit | framework libraries | adapters that connect `rn-forge-web` to each framework |
| `@rn-forge/ng`, `@rn-forge/ng-tailwind` and `@rn-forge/ng-bootstrap`, in ngkit | Angular libraries | shared code for Angular applications |
| `rn-forge-kiln`, the `kiln` command | command-line tool | the standard (the decisions, the reference and the runbooks), the archetypes, the [modules](generator.md#modules), and generating and checking repositories |

Some archetypes may also use pykit's `rn-forge-auth`, `rn-forge-sqlalchemy` and
`rn-forge-data`.
[The dependency set](../reference/standard-repo.md#3-the-dependency-set) lists
what each archetype must and may take.

Older commits and plans mention other components: a separate repository for the
standard, taskkit, `go-task-setup`, `docs-setup`, `mkdocs-site-setup`,
`spec-structure-setup`, `forge-core`, `forge-ci` and `docskit`. Each was retired
or never built.

## The graphs

Two different things connect these components, and they follow different rules.

The **library graph** says what is built on what. In this diagram, each arrow
goes from a library to what uses it:

```mermaid
flowchart TD
    commons["rn-forge-commons"] --> cli["rn-forge-cli"]
    commons --> web["rn-forge-web"]
    cli --> tooling["rn-forge-tooling"]
    cli --> apps["python-app, python-web-api and<br/>python-web-app repositories"]
    tooling --> kiln["kiln"]
    tooling --> tools["python-tool repositories"]
    web --> frameworks["rn-forge-django and<br/>rn-forge-fastapi"]
    frameworks --> webapps["python-web-api and<br/>python-web-app repositories"]
```

The library graph must have no cycles, so a library depends only on those above
it in the diagram. Commons, cli and tooling are the only rn-forge packages that
a developer tool such as kiln may be built on.

The **tooling graph** says which tool looks after which repository. It has no
such limit, because nothing in it is imported. So kiln can be built on pykit
while pykit uses kiln to generate its files, and that is not a cycle. kiln
itself imports no other product's tool and runs none.

pykit decides how its libraries depend on each other. kiln uses them and owns
the rules for repositories ([ADR-0002](../adr/ADR-0002.md)).

## Where a thing belongs

When two products need the same code, it moves into a library. A product never
imports another product, because the other's commands and rules would become
part of its own interface, and a fix in one would mean a release of both. This
table says which component the code belongs in:

| It is... | It lives in |
| -- | -- |
| useful to any program, and a Django application could use it | commons |
| the process and command-line shape of any program with a command line | cli |
| shared by developer tools, such as installing or upgrading the tool itself | tooling |
| a rule about repositories: what one looks like, what its CI does | kiln |
| a framework's code generator | that framework's library, as an optional `[codegen]` extra |

To place a function in a library, look at the types it takes and returns, not at
who calls it today.

No `[codegen]` extra exists yet, and kiln has no command that would run one.
[E10](../specs/epics/E1-E10/E10-kiln-generators/index.md) describes the plan:
kiln would find each generator through an entry point, a name that an installed
package registers, and would still import no framework. The extra would be for
development only, and kiln already refuses one among a repository's runtime
dependencies.

## Toolchain and boundaries

Every Python repository uses the same tools, so there is one type checker, one
shape of configuration and one format for failures to learn. The list is in
[the standard](../reference/standard-repo.md#1-one-entrypoint).

Type checking is strict. That shows where a value from an untyped third-party
library enters your code, and you give it a type once, there. A published
package also carries a `py.typed` file. Without it, whoever installs the package
learns nothing from the strict checking done in its repository.

Two checks guard what a repository may use, because declaring a dependency and
importing it are separate acts. The `rn-forge-deps` check, part of
`kiln doctor`, reads the dependencies you declare. The import contracts in
`.importlinter` cover what your code imports.

## rn-forge versions

If kiln wrote library versions into every repository and kept them up to date,
each release of a library would need a new commit in kiln. So kiln writes them
once and then lets go ([ADR-0018](../adr/ADR-0018.md)).

- **Python.** The rn-forge packages come from PyPI. `kiln new` writes each
  requirement once, as a range of versions. After that the repository and
  Dependabot own it, and `uv.lock` records the exact versions and hashes.
- **Angular.** `kiln new` adds ngkit's `@rn-forge/ng` from npm once, in an
  Angular web app. After that it is the repository's in the same way.

A pykit release that only adds things therefore needs nothing but a new lock,
and you can combine packages that were released at different times. kiln raises
the lowest version it accepts only when its templates call a newer API.

kiln's own pykit dependencies are ranges too. They are resolved in kiln's
separate environment, so they never have to agree with your repository's.

[The dependency set](../reference/standard-repo.md#3-the-dependency-set) lists
the forms of requirement that the `rn-forge-deps` check accepts.

## Apply sequence

`kiln apply` brings the files kiln owns up to date. It always takes the
[modules](generator.md#modules), each one concern of a repository, in the order
below, and skips those that the archetype does not use. The files named are the
main ones. *Seeded* means that kiln writes a file once if it is missing and then
leaves it to you.

1. **core:** `.editorconfig`, the block in `.gitignore`, and the seeded
   formatter settings.
1. **python:** the block of import contracts in `.importlinter`, and `cli.toml`
   for a tool that installs itself.
1. **node:** `.prettierrc` and the block in `.prettierignore`.
1. **docs:** `mkdocs.yml` with its navigation, each area's `_structure.md`
   rules, the architecture records and the releasing runbook. The other pages
   are seeded.
1. **tasks:** `Taskfile.yml` and `tasks/*.yml`.
1. **cicd:** the workflows, `.github/actions/setup` and
   `sonar-project.properties`.
1. **instructions:** the block in `AGENTS.md`, and `.rn-forge/kiln/standard.md`.

The modules only render. kiln writes nothing until all of them have, and then
writes their files together. Last, it runs the `kiln doctor` checks that cover
the files it owns. If one reports an error, kiln puts the files back and exits
non-zero. These checks do not look at whether a seeded file is still there or
what it says. [Ownership](generator.md#ownership) explains approvals and what
happens when an apply fails.

Rendering runs no other program. Only `kiln new` runs other tools' project
generators, such as `uv init`, and it does so before the first apply.

kiln keeps its configuration and its record of what it wrote in
`.rn-forge/kiln/`. It leaves the folders that other tools keep beside that one
alone.

Each module owns its configuration, options, files and checks, and kiln combines
them ([ADR-0001](../adr/ADR-0001.md)).
