# Show the work in Azure DevOps Boards

[Back to the ideas](index.md)

kiln's epics, features and stories already follow the shape of Azure DevOps work
items, so each field has a place to go ([ADR-0011](../../adr/ADR-0011.md)). A
sync would use that mapping. The files would stay the record, and Boards would
mirror them.

The first candidate is the blueprint repository, a `docs-site`
([F31.1](../epics/E31-E40/E31-archetypes/F31.1-catalogue-and-selectors.md)),
which holds only documentation.

**Open questions:**

- Does it copy in one direction only, or both?
- Do titles that start with `E<n>`, `F<n>.<m>` or `S<n>.<m>.<k>` suit a program
  that already numbers its own work, such as value increments and
  deliverables?
- How does CI hold the credentials it needs?
