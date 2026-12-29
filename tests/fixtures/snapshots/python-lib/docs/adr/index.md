# Decisions

When a choice looks odd later, the next person has to guess whether it was
deliberate, and may undo it or argue it all over again. A decision record, or
ADR, answers the question: what the situation was, what was chosen, what it
costs, and what else was considered.

Write one when you choose between real alternatives and the choice limits what
comes after, such as which database to use. A feature is not a decision, and
neither is a detail that is easy to change.

To add the first one, create `ADR-0001.md` in this folder from the template in
`docs/adr/_structure.md`, and list it below. The title says what you decided, so
that the list can be read by itself:

```markdown
| Record | Decision |
| -- | -- |
| [ADR-0001](ADR-0001.md) | Fetch each forecast once an hour, not on request |
```

A record that nothing links to fails `task lint`, because no reader could find
it.

There are no records of this repository's own yet. Replace this line with the
list.

<!-- BEGIN rn-forge kiln -->

## kiln's architecture baseline

kiln, the tool that generates this repository's standard files, also comes with
some design decisions for the code you write here, such as where settings are
read and how errors are raised. They follow from the kind of repository this is,
not from what your product does, and give the first feature a structure to start
from. [kiln's architecture baseline](kiln/index.md) lists them, and they bind
this repository as its own decisions do.

To depart from one, write a decision of your own that names the record and says
which part of it yours supersedes. Leave kiln's record as it is, because kiln
owns those files and `task lint` fails on an edit.

<!-- END rn-forge kiln -->
