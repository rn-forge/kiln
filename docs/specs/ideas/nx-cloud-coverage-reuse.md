# Reuse the coverage from Nx Cloud

[Back to the ideas](index.md)

Sonar, the code quality service, needs to know which lines the tests ran. A
`node-lib` can test in one of two jobs. After `test-local`, which runs on
GitHub's machine, the `sonar` job
[reuses the coverage](../epics/E31-E40/E35-ci/F35.7-coverage-and-the-sonar-gate.md)
those tests wrote. After `test-cloud`, which spreads the tests over Nx Cloud's
machines, `sonar` tests every project a second time.

The `coverage/` files are written on those other machines, which leads to the
open question: does Nx Cloud send them back to the job that started the tests?
If it does, `sonar` can reuse them in the same way.
