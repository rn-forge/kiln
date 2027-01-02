"""Every repository migration kiln still carries.

A migration converts a repository left by an older kiln into what this kiln
expects. Each lives in its own module and says when it can be removed.
`conversions.convert` rewrites a raw config document before it is validated;
`runner.run` is the one hook `kiln apply` and `kiln upgrade` call, before
planning.
"""
