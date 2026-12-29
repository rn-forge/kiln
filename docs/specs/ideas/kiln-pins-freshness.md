# Keep kiln's action versions current

[Back to the ideas](index.md)

The workflows kiln generates name each GitHub Action by its exact commit. Those
commits are listed in one file in kiln, `core/pins.toml`, which Dependabot,
GitHub's updater, cannot read. So nobody is told when one falls behind.

A repository that moves to kiln feels this. ngkit, for example, had Dependabot
update all its actions. On kiln, Dependabot leaves out the ones kiln pins, and
they move only when `pins.toml` changes and the repository takes a newer kiln.

There are two ways to do it:

- **Renovate**, another updater, with a regex manager: a pattern that teaches it
  to read `pins.toml`. It would open pull requests in kiln.
- **A `self:pins` task** in kiln that checks the file and reports what is out of
  date.
