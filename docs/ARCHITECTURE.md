# Architecture

`main.py` handles startup, the per-profile instance lock, onboarding, recovery, and
top-level errors. `config.py` owns identity and paths without writing on import.

`database.py` owns SQLite schema upgrades, transactions, settings, project/session
queries, backups, and crash recovery. Each operation opens its own connection, so
report workers do not share the UI thread's SQLite connection.

`services/tracker.py` owns the timer state machine and bounded persistence. Its
signals drive the UI. Clock, idle, and foreground monitoring are kept outside the
widgets. The Windows adapters declare their native signatures for x64 correctness.

`services/exporter.py` reads a transactionally consistent snapshot and writes files
atomically. Excel cells containing user/captured text are always strings. PDF uses
standard installed Windows fonts and HarfBuzz shaping; font coverage still depends
on those fonts. `services/runtime.py` handles logging and setup-profile suggestions.

`ui/` contains the dashboard/dialogs and background export coordination. Assets live
in `assets/`. `installers/windows/` is the direct-download setup implementation;
`scripts/` contains repeatable package builders. `packaging/` contains Store/release
metadata. `tests/` uses temporary data, never a developer's real tracking history.

Builds go under ignored `build/`; only current distributable outputs go under ignored
`dist/`. Local databases/reports are ignored. The old concept specification is
reference material, not an accurate description of every current implementation.

## Data lifecycle

User action -> tracker -> SQLite checkpoint -> UI signals. Pause/stop closes the
current activity segment. Startup finalizes interrupted sessions using their last
checkpoint and reports recovery. A new session can continue unfinished exam work;
completed exams are protected by database rules as well as the interface.

Reports explicitly describe browser values as page-title context, not verified URLs.
AI keywords remain a visual heuristic; this is not a proctoring/security boundary.
