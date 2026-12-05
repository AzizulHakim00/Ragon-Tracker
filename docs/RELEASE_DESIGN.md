# Rajon Tracker release design

## Intent

Preserve the offline Windows project timer, foreground application/title tracking,
idle pause, one-shot exam projects, and Excel/PDF reporting. Improve everyday
usability, reliability, setup, and maintainability. The owner authorized autonomous
design and implementation on 2026-09-23. University information is collected during
traditional installation or on first launch for portable/Store distributions.

## Approach

Continue with PySide6 and SQLite; a WPF rewrite would discard tested behavior and
increase migration risk. Keep the existing module boundaries and add focused
runtime, profile, export-worker, test, and release tooling. Work in the existing
checkout to retain the user's uncommitted latest source and avoid more version
folders. No Git history reset, external publication, account creation, or purchase.

## User experience

A navy/slate desktop dashboard with a restrained blue accent and readable Segoe UI.
Header shows app and institution. A prominent timer identifies the active project;
Start, Pause/Resume, and Stop/Finish are explicit. Search filters projects without
changing the running session. Tables allow keyboard selection and show mode/state.
Activity appears only while a session is running. Empty states explain the next
action. Settings includes institution, optional name, idle threshold, export folder,
and whether to record foreground titles. Reporting uses the selected project,
takes a fresh checkpoint, and runs outside the UI thread. User text is always plain.

First-run onboarding explains what is recorded and that nothing is uploaded.
University name is required (independent users can enter Independent); name is
optional. Users can change these later. Exam completion remains irreversible after
confirmation; interrupted exams may resume but completed exams cannot restart.
Quitting an idle app needs no confirmation; quitting during work saves the session.

## Reliability and storage

Data stays under LOCALAPPDATA/Rajon Tracker, with a test-only environment override
RAJON_TRACKER_DATA_DIR. Resource paths work both from source and a frozen package.
No storage side effects on module import. Preserve existing schemas/data; migrations
are additive. Use monotonic timing, explicit session states, bounded checkpoints,
crash recovery, transaction-safe deletion, batched totals, and SQLite backup.
Idle duration cannot overcount activity. Windows API bindings must work on x64.
One process per user/data directory prevents competing trackers. Rotating logs omit
captured titles. A visible error path replaces silent failure.

## Packaging and repository

One version source, dependency lock, pyproject metadata, tests, CI, build scripts,
architecture/contributing/security/privacy/release docs, and ignored runtime data.
Build outputs live only in ignored build/ and dist/. Ship an unsigned portable ZIP
and interactive per-user setup executable when locally verified. Setup preserves
existing data, supports silent installation, creates shortcuts, and registers an
uninstaller. Uninstall preserves user data by default. No automatic app launch or
installation on this workstation during validation.

Microsoft Store preparation includes an MSIX manifest generator and reproducible
packaging instructions requiring the real Partner Center identity. Store onboarding
runs on first launch because MSIX installation cannot host a custom setup wizard.
Unsigned local packages are not represented as signed, certified, or Store approved.
The owner must provide publisher identity, public support/privacy URLs, content
ratings, signing/account assets, and rights to redistribute branding before publish.

## Validation

Use isolated data folders throughout. Regression tests cover migrations, session
arithmetic, idle and crash recovery, active-project deletion, exam completion,
institution setup, literal spreadsheet text, export errors, and non-destructive
installation. Run the complete suite, offscreen UI smoke/visual checks, and frozen
app self-test. Record build hashes and remaining publication dependencies.
