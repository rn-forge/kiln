# E10 — kiln generators

As a product grows, you add parts that have the same shape each time, such as
another Django app. kiln writes some code when it creates a repository, but it
has no command for code you add to a framework later. This epic would give you
one, such as `kiln generate django app billing`.

It is a backlog item, to be worked out after release 1. Two things would bring
it back: release 1 has shipped, and the owner picks the epic up to elaborate it.
Until then it has no features or stories, and what follows is only the scope as
it is known today.

|  |  |
| -- | -- |
| **State** | New |
| **Tags** | deferred |
| **Entry criteria** | release-1 has shipped and the owner picks this up for elaboration |

## Scope, as known today

- **Framework code generators** are what is left to build:
  `kiln generate django app billing` and the like. kiln would supply only the
  command. The generators themselves would ship with the framework's runtime
  package, the library an application uses when it runs, such as
  `rn-forge-django`. They would be an optional extra of it, named `[codegen]`,
  and register under `rn_forge.kiln.generators` so that kiln can find them.
  They would sit in a subpackage that the rest of the library never imports.
  These two choices are D2 and D37 in kiln's original plan: kiln itself
  generates only the shape of a repository, and a generator is versioned
  together with the framework code it writes for.
- **`kiln generate package <name>` for the application archetypes**, the kinds
  of repository that hold an application, is no longer part of this epic. The
  command works today, for these and for `python-lib`. It moved to
  [F31.5](../../E31-E40/E31-archetypes/F31.5-internal-packages.md) on
  2026-12-18, with the web archetypes, and was put on release 1.

**Where kiln stops.** kiln generates the structure of a repository. Once, at
`kiln new`, it also writes a small starter inside `src/` and `tests/`
([F31.2](../../E31-E40/E31-archetypes/F31.2-new-python-repository.md),
[ADR-0010](../../../../adr/ADR-0010.md)). That starter is *seeded*, which means
that it belongs to the repository from then on. Generating code as the product
grows, such as a new app or model, stays the frameworks' job. A *managed* file,
one that kiln owns and keeps rewriting, never goes inside `src/`.

**The risk, and what guards against it.** The generators are for development. If
the library's own code came to depend on them, they would leak into what an
application needs at run time. Two things guard against that:

- An import-linter contract, a rule about which package may import which, in
  pykit, the repository that holds these libraries. It has to be there before
  the first generator module is written, and it already is.
- A check that `import rn_forge.django` works with no extras installed. The plan
  calls this a checklist item, but does not say which checklist.
