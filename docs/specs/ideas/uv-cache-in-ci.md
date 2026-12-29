# The uv cache in CI

[Back to the ideas](index.md)

uv, the Python package manager, keeps what it downloads in a cache. In CI, the
`setup-uv` action saves a cache at the end of a run and restores it in the next.
But the generated Taskfile sets `UV_CACHE_DIR: .uv-cache` for every task, so the
action probably saves a folder that no task writes to.

This has not been confirmed. First read the setup and post-step logs of a green
run, then propose a fix.
