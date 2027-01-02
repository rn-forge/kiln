# `node-lib` CI in a private repository

[Back to the ideas](index.md)

This has not been tried. It comes from reading the workflows, in which two
things look likely to go wrong.

**`git diff` cannot fetch what it needs.** Most checkouts that need the history
use `filter: tree:0`, which leaves out file contents until something asks for
them. They also set `persist-credentials: false`, so git keeps no token after
the checkout. When the test task, `ci:test`, runs `git diff`, git has to fetch
the missing contents. In a public repository that needs no token. In a private
one it should fail. The checkouts are in `ci.yml`, `_smoke.yml` and `_docs.yml`.
The one in `_release.yml` keeps its credentials and is not affected.

**Two features cost money.** GitHub's `dependency-review` and Pages need a paid
plan in a private repository.
