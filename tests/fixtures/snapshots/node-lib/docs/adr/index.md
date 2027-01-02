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
