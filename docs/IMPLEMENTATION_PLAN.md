# Windows release implementation plan

**Goal:** deliver one coherent Windows release candidate and a clean source repository.
**Spec:** [RELEASE_DESIGN.md](RELEASE_DESIGN.md)
**Stack:** Python 3.13, PySide6, SQLite, openpyxl, fpdf2, PyInstaller.

The owner requested autonomous execution. Independent work is assigned by file
ownership; integration and release verification remain the primary agent's work.
The existing checkout contains the latest uncommitted app, so it is retained.

## Shared contracts

- config exposes APP_VERSION, APP_DATA_DIR, DB_PATH, BASE_DIR, ICON_PATH,
  REPORT_LOGO_PATH, existing brand names, and ensure_app_storage().
- Existing database CRUD names remain. Add get_project_totals(), backup_database(path),
  recover_interrupted_sessions(), save_settings(mapping), get_sessions(project_id).
- TrackerService keeps existing signals and lifecycle methods; add
  checkpoint(), current_elapsed_seconds(), project_total_seconds(project_id).
- Settings keys: university_name, display_name, onboarding_complete,
  record_activity (1/0), idle_timeout_minutes, activity_poll_seconds, export_folder.
- Setup writes APP_DATA_DIR/onboarding.json with university_name/display_name;
  first launch imports it only when onboarding is incomplete, then shows consent.
- ui.dialogs exports OnboardingDialog, SettingsDialog, ManageProjectsDialog.
  OnboardingDialog writes settings only on successful acceptance.
- App entry accepts --self-test for a frozen, isolated, noninteractive smoke test.

## Tasks

- [ ] Core: tests first for timing/migration/data loss; implement safe database and
  tracking APIs, x64 monitor bindings, idle handling and crash checkpoints. Files:
  database.py, services/tracker.py, services/*monitor.py, tests/test_core.py.
- [ ] UX: tests first for onboarding persistence, project selection, exam controls;
  implement dashboard, accessible dialogs and stylesheet. Files: ui/*, assets/styles/*,
  tests/test_ui.py. Never block the UI thread with export work.
- [ ] Runtime and reports: isolated config paths, profile import, instance locking,
  startup errors/logging and backup. Tests assert real SQLite/profile changes and
  escaped spreadsheet values; report output includes institution and handles errors.
- [ ] Distribution: safe interactive installer and uninstall, versioned build output,
  MSIX generation with required publisher inputs; regression tests use temporary
  folders and never write the real registry or shortcuts.
- [ ] Repository and release: dependency pins/metadata, Windows CI, documentation,
  run full suite, render UI, build app/setup, run frozen self-test, produce hashes,
  inspect final diff and resolve critical/important review findings.

## Review focus

Clock changes/sleep cannot corrupt totals. Closing or crashing mid-exam must not
lose saved time. Unicode/long/formula-like user input must not execute in Excel or
break reports. Updates must preserve data and settings. Store configuration must
fail clearly when publisher identity/tools are missing, rather than claim readiness.

## Execution record

- Initial source audit complete; existing edits retained. No existing automated
  assertion suite or dependency manifest; old test_pdf.py writes live data and will
  be replaced by isolated regression tests.
- Runtime works outside the sandbox; Windows Store Python launcher cannot start
  inside it. Test/build commands will use approved runtime access.
