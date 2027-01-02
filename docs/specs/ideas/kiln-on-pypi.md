# Publish kiln to PyPI

[Back to the ideas](index.md)

A repository runs the kiln it is pinned to straight from GitHub. The address is
`KILN_GIT` in kiln's code, and `kiln_command` builds the command around it. If
kiln were on PyPI, that command would become `uvx rn-forge-kiln@<version> kiln`:
shorter, and with a version in place of a commit.

kiln would publish itself with `[ci] release = "pypi"`, the
[release mode](../epics/E31-E40/E40-releases/F40.2-publishing-to-pypi.md) that
repositories of several Python libraries already use. kiln accepts that mode
only for `python-lib` today, and kiln itself is a `python-tool`, so this would
have to change first.

**Open question:** do other `python-lib` repositories want PyPI?
