# E10 — kiln generators

|  |  |
| -- | -- |
| **State** | New |
| **Tags** | deferred |
| **Entry criteria** | release-1 has shipped and the owner picks this up for elaboration |

backlog, to be elaborated after release-1

## Scope, as known today

- **`kiln generate package <name>` for the application archetypes** — moved to
  [F31.5](../../E31-E40/E31-archetypes/F31.5-internal-packages.md) on
  2026-12-18, with the web archetypes, and put on release 1.
- **Framework code generators** — `kiln generate django app billing` and the
  like. The generators themselves ship as `[codegen]` extras of their runtime
  package, in a subpackage the runtime surface never imports, registered under
  `rn_forge.kiln.generators`; kiln supplies only the command surface (D2,
  D37).

The boundary for these generators is: kiln generates repo structure and, once at
`kiln new`, a minimal seeded starter inside `src/` and `tests/`
([F31.2](../../E31-E40/E31-archetypes/F31.2-new-python-repository.md),
[ADR-0010](../../../../adr/ADR-0010.md)); ongoing code generation, such as a new
app or model, stays the frameworks' job. Managed files never go inside `src/`.

Risk carried into this epic, and its guard: the codegen extra leaking into the
runtime surface — pykit's import-linter contract exists before the first codegen
module, and `import rn_forge.django` with no extras is a checklist item.
