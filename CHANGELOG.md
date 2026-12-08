# Changelog

## 1.2.1 - 2026-12-08 (recording fix candidate)

- Replaced in-process Qt Multimedia screen recording with bounded selected-screen frame capture and a separate software H.264/AVC encoder for Windows-compatible MP4.
- Stop capture before finalization; reject incomplete files, clean failed partial clips, and report encoder errors without terminating the dashboard.
- Added explicit legacy MP4 conversion, preserving originals on failure.
- Added real H.264 encode/decode, process lifecycle and legacy conversion checks, including packaged startup.
- Kept the existing SQLite schema, local reports, consent, visible monitoring controls and retention. Windows desktop acceptance and third-party redistribution review remain required.

## 1.2.0 - 2026-12-08

- Added consent-based exam screen clips, a floating status indicator, configurable keyword triggers, clip limits, retention, playback, and event metadata in reports.
- Fixed activity opt-out, monotonic timing, five-second persistence, idle activity trimming, and atomic exam completion.
- Added Pause/Resume, project search, archived-project access, and foreground display.
- Fixed selected-project exports, export-folder preferences, background report work, project selection preservation, and x64 Windows API signatures.
- Restored release-build helpers and corrected installer payload packaging.
- Added recording policy, native video encoding, runtime, and UI regression checks.

## 1.1.0 - 2026-09-23

- Guided university/profile setup and local-activity privacy controls.
- Refreshed dashboard, explicit timer controls, project search, and clearer modes.
- Checkpointed tracking, interrupted-session recovery, and safer exam completion.
- Data-preserving Windows setup and uninstall.
- Institution-aware Excel/PDF reports, Unicode shaping, and literal spreadsheet text.
- Isolated regression tests, reproducible build scripts, dependency pins, Windows CI,
  and Microsoft Store packaging preparation.

This is the first release candidate from the reorganized project. Certification,
publisher signing, and public release are separate from local build verification.
