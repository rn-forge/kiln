# E12 design — kiln's architecture baseline

Shared by [F12.1](F12.1-python-baseline.md), [F12.2](F12.2-web-baseline.md) and
[F12.3](F12.3-commands-record.md). The decision is
[ADR-0010](../../../../adr/ADR-0010.md). Everything a builder copies — record
text, template text, contract text — is on this page verbatim. Once a story is
done, its templates are the only home of that text, and the copy here is not
maintained.

*Rewritten 2026-11-19 (owner decisions).* The records moved from
`.rn-forge/kiln/baseline/` to `docs/adr/kiln/`, and their IDs from `B-<nnnn>` to
`ARCH-<nnnn>`. They render with the `mkdocs` profile only, the contracts render
in kiln's managed `.importlinter` block, and every repository on kiln receives
both at its next pin. ARCH-0004's error rule follows `rn-forge-web`'s problem
registry, and ARCH-0005 names the client task of
[F5.5](../../E1-E10/E5-web-archetypes/F5.5-web-app-api-client.md). The earlier
text is in git history.

## The catalogue

Each record is one template, rendered when its predicate over `KilnConfig` holds
and `config.docs.profile == "mkdocs"`.

| Record | Title | Rendered when | Enforced by |
| -- | -- | -- | -- |
| ARCH-0001 | Dependencies point inward; I/O lives at the edges | `not config.is_workspace and not config.is_node_lib` | `dependencies-point-inward` in `.importlinter` |
| ARCH-0002 | Errors, settings and logs each cross one boundary | `not config.is_workspace and not config.is_node_lib` | review |
| ARCH-0003 | A library's surface is explicit and inert | `config.is_workspace` | pyright strict; `packages-are-independent` |
| ARCH-0004 | HTTP is an adapter at the edge | `config.backend == "fastapi"` | `framework-stays-at-the-edge` and `dependencies-point-inward` |
| ARCH-0005 | The API schema is the contract between backend and frontend | `config.is_web_app and config.backend == "fastapi"` | `task web:client` and its CI check |
| ARCH-0006 | Commands are a package, one module per command or group | `config.document.cli is not None and config.manifest.layout != "workspace"` | `commands-are-independent` in `.importlinter` |

What each cell gets:

| Cell | Records |
| -- | -- |
| `python-app`, `python-tool` | ARCH-0001, ARCH-0002, ARCH-0006 when `[cli]` is set |
| `python-lib` | ARCH-0003 |
| `python-web-api`, FastAPI | ARCH-0001, ARCH-0002, ARCH-0004, ARCH-0006 when `[cli]` is set |
| `python-web-app`, FastAPI + Angular | ARCH-0001, ARCH-0002, ARCH-0004, ARCH-0005 |
| `node-lib` | none |
| Django cells (deferred) | ARCH-0001, ARCH-0002 |

A record links only to records that render in every cell it renders in, so no
cell has a dead link: ARCH-0002, ARCH-0004 and ARCH-0006 link ARCH-0001, and
ARCH-0005 links none.

## Why `docs/adr/kiln/`, and why `ARCH-`

- **The link a deviation needs.** A repository departs from a record through an
  ADR of its own in `docs/adr/`, which names the record. mkdocs `--strict`
  fails a link out of `docs/`, so a record under `.rn-forge/` could be named
  only as a bare path. Under `docs/adr/kiln/` it is a link, and the record and
  the ADR that supersedes it sit on the same site.
- **The split.** Rules about the repository — `standard.md`, `config.toml`,
  `state.json` — stay in `.rn-forge/kiln/`, read by maintainers and tooling.
  Decisions about the product's design are ADR-shaped, and live with the ADRs.
- **`ARCH-<nnnn>`.** Not `ADR-`, which is the repository's own series. Not
  `KILN-` or `K-`: kiln's own decisions are already cited as "kiln ADR-0005"
  across rendered files, and "KILN-0005" would read as the same thing. Not
  `B-`, which says nothing to a reader who has not met the word "baseline".
  `ARCH-0001` names what it constrains.
- **No collision with the docs checks.** kiln's ADR naming and status checks
  read only the pages directly in `docs/adr/`
  (`modules/docs/pages.py:content_pages`), so `docs/adr/kiln/ARCH-0001.md`
  needs no exemption. The link and orphan checks do read it: every record must
  be reachable from the nav, which is why `docs/adr/index.md` carries kiln's
  block.

## Where the records live

- **Paths.** `docs/adr/kiln/<id>.md` for each record, plus
  `docs/adr/kiln/index.md`, all **managed**. Rendered only when
  `config.docs.profile == "mkdocs"` and at least one record applies. A repo
  with another profile, or a `node-lib`, renders none of them; its contracts
  still render.
- **The catalogue** — IDs, titles and predicates, no text — is
  `src/rn_forge/kiln/modules/core/architecture.py`, because three concern
  modules read it (`docs` renders the records, `instructions` points at them,
  `python` renders the contracts) and a concern module imports `core`, never a
  sibling (`.importlinter`, "a concern module imports core, never a sibling").
- **The renderer** is the `docs` module, which already owns `docs/adr/`: the
  record templates are `modules/docs/templates/docs/adr/kiln/<id>.md.j2` and
  `index.md.j2`. No new module, so no registry or manifest change.
- **Provenance.** The first line of every record file and of the index is the
  one `docs/adr/_structure.md` uses:
  `<!-- Generated by kiln {{ kiln_version }} from .rn-forge/kiln/config.toml — do not edit; run 'kiln apply' -->`,
  followed by one blank line.
- **Formatting.** Every rendered file is mdformat-clean under the seeded
  `.mdformat.toml`, whose `exclude` a repository that already exists never
  receives. The texts below were checked with `mdformat --check` under kiln's
  own `.mdformat.toml`, provenance line in place, on 2026-11-19.
- **Who reads them.** `docs/adr/index.md` gains kiln's block, which links the
  index and makes every record reachable from the nav. `standard.md` gains a
  section, and the `AGENTS.md` block a bullet, both pointing at
  `docs/adr/kiln/index.md`, both rendered only when records render.

## The index

`modules/docs/templates/docs/adr/kiln/index.md.j2`, where `records` is the list
of `(id, title)` pairs this config renders, in ID order:

```markdown
<!-- Generated by kiln {{ kiln_version }} from .rn-forge/kiln/config.toml — do not edit; run 'kiln apply' -->

# kiln's architecture baseline

The design decisions kiln's canon makes for this repository's product code. They
hold whatever the product is, and they bind every change to it. kiln owns these
files: an edit here is drift, and `task lint` fails on it.

| Record | Decision |
| -- | -- |
{% for id, title in records %}| [{{ id }}]({{ id }}.md) | {{ title }} |
{% endfor %}
## Deviating

A repository that departs from a record writes a decision of its own in
[the decision log](../index.md), naming the record, the part of it that it
supersedes, and why. The record here stays unchanged. A record that is wrong for
every repository is changed in kiln.
```

The rendered file ends in exactly one newline. There is exactly one blank line
between the last table row and `## Deviating`.

## kiln's block in `docs/adr/index.md`

`docs/adr/index.md` is seeded, so a link added to its template would reach new
repositories only, and an existing repository would fail `orphan-page` at its
next pin. kiln appends a managed block instead, as it does to `AGENTS.md`:
`ManagedBlock("rn-forge kiln", comment="<!--")`, block template
`modules/docs/templates/docs/adr/index.block.md.j2`, exactly:

```markdown
## kiln's architecture baseline

kiln's canon decides part of this repository's product design, in
[kiln's architecture baseline](kiln/index.md). A decision here that departs from
one of those records names it, and says which part it supersedes.
```

## The tiers and their contracts

ARCH-0001 names the tiers. The `layers` contract encodes them, top to bottom:

| Line | Layers | Meaning |
| -- | -- | -- |
| 1 | `(main) : (commands) : (product) : (app) : (http)` | entry points; `:` lets them import each other |
| 2 | `(services) \| (adapters)` | `\|` makes them independent of each other |
| 3 | `(domain)` | imports nothing above it |

Parentheses make every layer optional, so the contract holds on a package that
has none of them yet. It was checked against import-linter 2.15: a missing
optional layer passes, and `services` importing `adapters` breaks the contract.

**Single-package archetypes** (`python-app`, `python-tool`, and the web
archetypes' API member). The rendered `.importlinter` gains this contract inside
kiln's block, after `frameworks-come-from-rn-forge`, with one blank line between
them. It renders whenever `workspace` is false and `own_contracts` is false,
whatever the docs profile. For a package `demo` the text is exactly:

```ini
; kiln's architecture baseline, ARCH-0001: imports point inward. Every layer is
; optional, because a tier exists only once code needs it, so this holds on a
; fresh repo and fails on the first import that points upward.
[importlinter:contract:dependencies-point-inward]
name = Imports in demo point inward (ARCH-0001)
type = layers
containers =
    demo
layers =
    (main) : (commands) : (product) : (app) : (http)
    (services) | (adapters)
    (domain)
```

The workspace archetype, `python-lib`, gets no `layers` contract. ARCH-0003
governs it, and its `packages-are-independent` contract is unchanged.

**FastAPI** (`config.backend == "fastapi"`) also gains this contract, after
`dependencies-point-inward`, with one blank line between them. For a package
`demo_api` the text is exactly:

```ini
; kiln's architecture baseline, ARCH-0004: the web framework stops at the entry
; points. `.**` matches the modules below each package, so this holds before the
; package exists.
[importlinter:contract:framework-stays-at-the-edge]
name = demo_api's domain and services import no web framework (ARCH-0004)
type = forbidden
source_modules =
    demo_api.domain.**
    demo_api.services.**
forbidden_modules =
    fastapi
    starlette
allow_indirect_imports = False
```

**The known gap.** `demo_api.domain.**` does not match the package
`demo_api.domain` itself, so an import in `domain/__init__.py` is not caught.
Naming `demo_api.domain` in `source_modules` would close the gap, but
import-linter then fails with `Module 'demo_api.domain' does not exist` on every
repository that has not created the package yet. A render cannot know which
packages exist ([ADR-0004](../../../../adr/ADR-0004.md)), so the gap stays open
and is left to review.

**Commands** (ARCH-0006). Wherever ARCH-0006 renders and the `[cli]` table's
targets name two or more distinct modules, the contract renders after
`dependencies-point-inward`, with one blank line between them. Its modules are
the module part of each `[[cli.commands]] target`, deduplicated and sorted. With
fewer than two there is nothing to keep apart, and the section does not render.
For a package `demo` whose targets are `demo.commands.hello:hello` and
`demo.commands.sync:app`, the text is exactly:

```ini
; kiln's architecture baseline, ARCH-0006: no command module imports another.
; The modules are the targets of the [cli] table. A module that no target names
; is shared, and any command may import it.
[importlinter:contract:commands-are-independent]
name = demo's command modules do not import each other (ARCH-0006)
type = independence
modules =
    demo.commands.hello
    demo.commands.sync
```

The modules come from the config, not from the source tree, so every module
named exists whenever the command line runs, and no wildcard is needed.
`independence` also forbids indirect imports, so a shared module that imports a
command module breaks the contract too.

## The starter follows the records

The seeded starter
([F4.9](../../E1-E10/E4-generator/F4.9-seeded-starter-source.md)) is the first
code a repository has, so it must not depart from its own records. Checked
2026-11-19:

| Cell | Starter | Against the records |
| -- | -- | -- |
| `python-app`, `python-tool` | `main.py`, `commands.py`, `product.py` | holds: entry points only, no I/O, no settings |
| `python-lib` | `settings.py`: `DEFAULTS` and `merge_settings(**overrides)` | holds: ARCH-0003, values arrive as arguments |
| FastAPI | `app.py`, `routes.py`, `errors.py`; `ItemNotFound(Exception)` | departs: routers are not in `http` (ARCH-0004), and the error is not an `AppException` (ARCH-0002) |

S12.2.4 moves the FastAPI starter to `http/items.py` and `domain/errors.py`,
with `ItemNotFound(AppException)`. A repository already scaffolded keeps its
seeded files.

ARCH-0006 changes the `python-app` and `python-tool` row (checked 2026-12-13):
`commands.py` is a module, not a package. S12.3.4 seeds `commands/__init__.py`,
holding only its docstring, and `commands/hello.py`, and the starter's `[cli]`
target becomes `<package>.commands.hello:hello`. No `output.py` is seeded: it is
written once two commands share output. A repository already scaffolded keeps
its `commands.py`; kiln does not move it and `kiln doctor` does not report it.

## Changing a record

- Record IDs are global and permanent. A retired record stops rendering, and its
  ID is listed on this page as retired, never reused.
- A record's text changes through the render matrix's approval
  ([F4.4](../../E1-E10/E4-generator/F4.4-render-matrix.md)). A changed record
  changes the architecture of every repository it applies to at its next pin,
  so the change is noted as breaking.
- A new record is an owner's story that approves its text, followed by a build
  story, exactly as F12.1 and F12.2 are structured.

## Record texts

Each template is its provenance line, one blank line, then the text as shown,
with no Jinja in it. The file ends in exactly one newline.

### ARCH-0001

`modules/docs/templates/docs/adr/kiln/ARCH-0001.md.j2`: the provenance line, a
blank line, then exactly:

```markdown
# ARCH-0001 — Dependencies point inward; I/O lives at the edges

**Status:** accepted · **Scope:** every module under this repository's root
package

## Decision

Product code is arranged in three tiers, directly under the root package, and
imports point only downward:

1. **Entry points** — `main`, `commands`, `product`, `app` and `http`: where a
   process, a command line or a web server comes in. They parse input, build
   what the request needs, call a service and present its result. They hold no
   business rule.
1. **`services` and `adapters`**, side by side and independent of each other. A
   service is one use case, written against protocols that `domain` defines.
   An adapter is the only code that touches the outside world — a database, a
   file, a subprocess, another API, a queue — and implements one of those
   protocols.
1. **`domain`** — the types, rules and protocols the product is about. It does
   no I/O and imports nothing above it.

Entry points choose which adapter a service gets; nothing else does. A tier is
created when the first code needs it: a repository with one command and no I/O
has only `commands`.

## Consequences

- `domain` and `services` are tested without a network, a disk or a framework. A
  fake adapter is a small class that implements the protocol.
- Replacing a storage engine or an upstream API is a new adapter and one changed
  line of wiring.
- The cost is indirection: a protocol and an adapter where a direct call would
  do. A repository pays it only for the I/O it actually has.
- A module outside these names, such as `utils`, is not constrained.

## Influences

The `dependencies-point-inward` contract in `.importlinter` enforces the order.
Each tier in it is optional, so the contract holds on a repository that has not
created a tier yet and bites the first import that points upward.
[ARCH-0002](ARCH-0002.md) says what crosses the entry-point boundary.

## Alternatives considered

- **Layering by technical kind** (`models`, `views`, `controllers`). It shapes
  the product around its framework, and the rules cannot be tested without
  that framework.
- **No prescribed structure.** Each repository would re-decide it, and no import
  contract could say when code landed in the wrong place.
- **Full domain-driven design** — aggregates, repositories, a unit of work. It
  presumes a domain rich enough to need them. A dashboard does not have one,
  and this record has to hold for both.
```

### ARCH-0002

`modules/docs/templates/docs/adr/kiln/ARCH-0002.md.j2`: the provenance line, a
blank line, then exactly:

```markdown
# ARCH-0002 — Errors, settings and logs each cross one boundary

**Status:** accepted · **Scope:** every module under this repository's root
package

## Decision

- **Errors.** Product code raises `AppException` from `rn-forge-commons`, or a
  subclass of it for a failure a caller can act on, with an `error_code` and
  its context as keyword data. Code does not catch an exception only to log
  and re-raise it. An entry point is the one place an exception becomes an
  outcome: an exit code, which `rn-forge-cli` maps, or an HTTP response.
- **Settings.** Configuration is read once, at startup, by an entry point, into
  one typed and immutable settings object, which is passed down. Nothing below
  the entry points reads an environment variable or a configuration file.
- **Logs.** Code logs through `AppLogger` from `rn-forge-commons`, with context
  as structured fields rather than interpolated text. Logging is configured
  once, by an entry point. Output meant for a user is the entry point's to
  write; everything else is a log line.

## Consequences

- A test sets configuration by constructing the settings object. It never
  patches the environment.
- A caller branches on an exception's type or `error_code`, never on its
  message.
- Every failure is reported once, where it is handled, with the context it was
  raised with.
- The cost is plumbing: settings and collaborators are passed through
  constructors instead of imported from wherever they are needed.

## Influences

[ARCH-0001](ARCH-0001.md) defines the entry points. No import contract can see
an environment read or a stray `print`; this record is enforced by review.

## Alternatives considered

- **A settings module imported wherever a value is needed.** Every importer
  gains a hidden dependency on the process environment, and tests start to
  depend on the order they run in.
- **Result types instead of exceptions.** They are foreign to the Python
  libraries this code calls, so every boundary would convert between the two.
- **Each module choosing its own logger and format.** Logs from one request
  could no longer be correlated or filtered by field.
```

### ARCH-0003

`modules/docs/templates/docs/adr/kiln/ARCH-0003.md.j2`: the provenance line, a
blank line, then exactly:

```markdown
# ARCH-0003 — A library's surface is explicit and inert

**Status:** accepted · **Scope:** every package in this workspace

## Decision

- **Explicit.** Each package declares its public API in its `__init__.py`,
  listed in `__all__`. Every other name is private, and internal modules take
  a leading underscore.
- **Inert.** Importing a package does nothing but define names: no I/O, no
  environment reads, no logging configuration, no global registration.
- **Configured by its caller.** A library never reads configuration itself.
  Values arrive as arguments. It logs through `AppLogger` from
  `rn-forge-commons` and never installs a handler; that is the application's
  job.
- **Its own errors.** Each package raises exceptions from one hierarchy rooted
  in `AppException`, so a caller can catch everything the package raises with
  one type.
- **Versioned surface.** Removing or changing a public name is a breaking change
  under the package's version. A name is deprecated for at least one minor
  release before it is removed.

## Consequences

- A caller can depend on exactly what `__all__` lists, and on nothing else.
- Importing a package in a test, a script or an application costs nothing and
  changes nothing.
- The cost is ceremony: a public name is declared twice, once where it is
  defined and once in `__all__`.

## Influences

pyright strict reports use of a private name from outside its module. The
`packages-are-independent` contract in `.importlinter` keeps the workspace's
packages from depending on each other silently. The rest is enforced by review.

## Alternatives considered

- **Everything importable is public.** Then every internal rename is a breaking
  change, and the version stops meaning anything.
- **A library that reads its own settings from the environment.** Two
  applications that use it differently cannot share a process, and its tests
  depend on the machine they run on.
```

### ARCH-0004

`modules/docs/templates/docs/adr/kiln/ARCH-0004.md.j2`: the provenance line, a
blank line, then exactly:

```markdown
# ARCH-0004 — HTTP is an adapter at the edge

**Status:** accepted · **Scope:** the API service's root package

## Decision

- **`app` builds the application.** It loads settings, and registers the
  routers, the error registry and the middleware. Routers live in `http`, one
  module per resource.
- **Handlers are thin.** A route handler parses the request, calls one service
  and maps the result to a response model. No business rule, query or outbound
  call lives in a handler.
- **The wire format is its own.** Request and response models are defined in
  `http`, separately from `domain` types, and converted at the handler.
- **The framework stops at `http`.** Services and adapters reach handlers
  through FastAPI's `Depends`, declared only in `http`. `domain` and
  `services` never import FastAPI or Starlette.
- **One error shape.** `app` builds one `ProblemRegistry` from `rn-forge-web`:
  `default_registry()`, then `register` for each of the product's own
  exceptions, or `register_hierarchy` for an `AppException` hierarchy. Every
  error response is the RFC 9457 problem body that registry gives the
  exception's type. A handler raises; it never builds an error response
  itself.
- **The event loop never blocks.** Handlers are `async def`, and a blocking call
  runs in a worker thread, not on the loop.

## Consequences

- A service is tested without the application. An API test drives the real
  application through the test client and checks the wire format.
- A domain type can be renamed or reshaped without changing the public API.
- Clients see one error format, the problem body, whichever route failed.
- The cost is a second set of models, and a conversion in each handler.

## Influences

The `dependencies-point-inward` contract in `.importlinter` places `app` and
`http` among the entry points ([ARCH-0001](ARCH-0001.md)). The
`framework-stays-at-the-edge` contract forbids FastAPI and Starlette in `domain`
and `services`. Errors follow [ARCH-0002](ARCH-0002.md).

## Alternatives considered

- **Logic in route handlers.** Every test of a rule needs the whole application,
  and two routes that share a rule copy it.
- **Domain types as response models.** Every internal rename becomes a breaking
  change to the API.
- **Error responses built per route.** Clients meet several error shapes, and
  status codes drift between routes.
```

### ARCH-0005

`modules/docs/templates/docs/adr/kiln/ARCH-0005.md.j2`: the provenance line, a
blank line, then exactly:

```markdown
# ARCH-0005 — The API schema is the contract between backend and frontend

**Status:** accepted · **Scope:** the API service and the frontend workspace

## Decision

- **One definition.** The backend's OpenAPI document is the only definition of
  the API. The frontend's API client, and its request and response types, are
  generated from it and never written by hand.
- **Backend first.** An API change is made in the backend. Regenerating the
  client then shows, at compile time, every frontend call it broke.
- **Rules live in the backend.** The frontend owns presentation and interaction
  state. Business rules and authorization decisions are the backend's. The
  frontend repeats a validation only to give the user earlier feedback, never
  as the check that counts.

## Consequences

- The two halves cannot silently disagree about a field's name or type.
- A frontend change never needs a backend rule copied into it.
- The cost is a generation step between an API change and the frontend work that
  uses it.

## Influences

`task web:client` regenerates the client from the API's OpenAPI document, and CI
fails when the committed client differs from the one the API produces. The API's
own shape is the backend's records.

## Alternatives considered

- **Hand-written client types.** They drift from the API one field at a time,
  and nothing notices until a request fails at runtime.
- **Business rules duplicated in the frontend.** The two copies diverge, and the
  one the user sees is not the one that is enforced.
```

### ARCH-0006

`modules/docs/templates/docs/adr/kiln/ARCH-0006.md.j2`: the provenance line, a
blank line, then exactly:

````markdown
# ARCH-0006 — Commands are a package, one module per command or group

**Status:** accepted · **Scope:** the `commands` package of a repository with a
command line

## Decision

`commands` is a package, never a single module. A root command has a module of
its own, and a group of commands has one module for the group:

```text
<package>/commands/
    __init__.py     its docstring; it defines no command
    <command>.py    one root command, then its own helpers
    <group>.py      one group, then its commands and their helpers
    output.py       once commands share it: JSON-or-text output,
                    renderers, shared options
```

- A **command module** is one that a target in the `[cli]` table names. A
  command is a plain function, and a group is the object its module exposes.
- A command module never imports another command module. When two commands need
  the same step, the step is a service, or it goes in a module of `commands`
  that no target names, such as `output` or a shared prompt.
- Only `output` sets the console's output mode or branches on it.
- A command module imports what [ARCH-0001](ARCH-0001.md) lets an entry point
  import, and the shared modules of `commands`.

## Consequences

- A command and its helpers are read in one file. A change to one command
  touches its module, and a reviewer can see what it reaches.
- Two commands cannot drift apart in how they print JSON, count findings or set
  an exit code, because the code that does it exists once.
- A command that does too much shows up as a large module, not as helpers
  scattered through a shared file.
- The cost is a package of small files for a tool with two commands.

## Influences

The `commands-are-independent` contract in `.importlinter` lists the modules the
`[cli]` table names and fails when one imports another, directly or through a
shared module. The rule about the output mode is left to review.

## Alternatives considered

- **One `commands.py`.** It works for two commands and fails at ten, and the
  move to a package comes late, as a refactor of its own.
- **A module per command, even inside a group.** It splits a group's shared
  helpers across files, or pushes them into `output`, where they do not
  belong.
- **Commands discovered from the package.** It saves one line per command and
  loses the one place that lists the command line. A module imported by
  accident becomes a command.
- **A class per command or group.** The same namespace, one more level of
  indentation, and a `self` that nothing uses.
- **Helpers in a command module that other commands import.** That is how a
  single `commands.py` becomes a ball of helpers.
````
