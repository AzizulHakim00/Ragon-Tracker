# Contributing

Use Windows x64 with Python 3.13. Create a virtual environment and install
`requirements-lock.txt`. Work on a branch, keep changes focused, and run the commands
in README before submitting a pull request. Do not commit generated packages,
private tracking databases, reports, virtual environments, certificates, or keys.

Tests use temporary databases and offscreen Qt. Never run tests against your normal
profile. All new database migrations must preserve existing records; installer
updates must preserve the data directory. Regression tests should cover timing,
session state, privacy controls, and file operations affected by a change.

Keep UI text plain, keyboard navigation usable, and error messages actionable.
Recheck the dashboard and dialogs at Windows display scaling of 100%, 125%, 150%,
and 200% before a public release. Add screenshots to a PR only with sample data.

Change the version in `config.py` and project metadata together, update CHANGELOG,
then run the build script. Publisher identity and signing belong to the release
owner, never hard-coded developer account details.
