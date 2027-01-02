# Publish the CI planner on its own

[Back to the ideas](index.md)

The planner, `kiln-devops`, ships inside kiln, so a repository gets a new one
only by upgrading kiln. It could be a second package built from kiln's
repository, with its own version. Each repository on kiln would then pin it
separately in its configuration, and a change to the planner alone would need no
kiln upgrade.

That brings a failure that cannot happen today. kiln generates the workflow, and
the workflow calls the planner. With two pins, a workflow could call a
subcommand that the pinned planner does not have. Weigh the gain against that.
[ADR-0017](../../adr/ADR-0017.md) says why the planner ships inside kiln now.
