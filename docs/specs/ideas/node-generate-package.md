# Generate a library in a `node-lib`

[Back to the ideas](index.md)

To add a library to a `node-lib` today, you run Nx's own generator with the
flags in [the runbook](../../runbooks/creating-a-repo.md#a-node-libs-libraries).
You then run `nx lint <lib> --fix`, because the generated package lists
`@angular/common`, which it does not use, and `@nx/dependency-checks` fails on
it.

With this idea, `kiln generate package` would do both: run the standard
`nx g @nx/angular:library`, with flags that kiln chooses, and then the fix.
Until then kiln leaves the flags to the repository.
