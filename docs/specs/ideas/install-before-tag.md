# Install a package before tagging it

[Back to the ideas](index.md)

Today CI checks a release after it is published: the `verify-release` job
installs what was released into a clean environment. If the package is broken,
CI catches it, but the broken tag is already public and stays there.

With this idea, the `release` job would do the check first. For each package, in
dependency order, it would install `git+…@$GITHUB_SHA` (the package at the
commit being released) into a clean virtual environment and import it. A package
that fails would not be tagged, and neither would the packages that depend on
it. `verify-release`, the check after publishing, would then go away.

It becomes worth doing when any of these is true:

- Packages have users outside the owner's own repositories.
- Version pins move automatically.
- A broken tag has reached someone who uses the package.
