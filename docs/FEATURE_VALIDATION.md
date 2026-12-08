# Exam recording and reliability branch

Work is isolated on `feature/exam-recording-and-reliability`, based on commit
`88bac68`. Version 1.2.0 contains the runtime fixes
and recording feature. Main stays on its original import.

## User workflow

1. Open Settings and enable foreground activity and automatic exam clips.
2. Configure comma-separated keyword matches, clip tail, storage budget, and retention.
3. Create an Exam project. Start it, select a screen, and accept the disclosure.
4. Watch the floating monitoring status. Matching foreground titles or app executables start local MP4 clips.
5. Pause/Resume or finish the exam. Stop monitoring is also available on the floating indicator, and is retained as an event.
6. Open Exam recordings for playback, consent and error details, and clip deletion.
7. Export a selected project to include event metadata in Excel or PDF.

Defaults are a 30-second tail, 120-second maximum per clip, 512 MB storage budget,
and seven-day retention. A persistent match extends the tail and can start a new clip
after a completed one. Expiry runs when a monitored session starts. The budget is
checked once per second, so encoder buffers can briefly exceed it.

## Fixed behavior

- Activity opt-out stops foreground queries and closes the current activity segment.
- A monotonic clock measures elapsed time and five-second checkpoints preserve progress.
- Project totals include each session once. The main timer shows the current session.
- Idle detection removes the idle tail from both session time and activity records.
- Session completion and exam completion commit together.
- Pause/Resume, foreground display, project search, archived-project access, and selection preservation work through the dashboard.
- Reports use the selected project and saved export folder, and write in a worker thread.
- Windows native declarations handle 64-bit window handles and idle tick rollover.
- Build helpers generate the app, setup payload, and checksum file. The app bundle includes the runtime modules required by PDF export.

## Validation

On 2026-12-08, the Windows x64 environment passed 57 tests using CPython 3.12.16
and PySide6 6.10.2. The source startup check passed at 100%, 125%, 150%, and 200%
scales. Dashboard, settings, and consent previews were inspected with sample data.
The packaged executable passed its isolated startup and MP4 encoder availability
checks. The portable ZIP passed integrity checks and contained the multimedia
plugin and FFmpeg codec DLLs. Its 391 files excluded tracking databases, clips,
reports, and signing keys. Portable ZIP and setup SHA-256 checksums were verified.

The recording tests encoded generated frames and checked media playback metadata.
Real desktop capture and a complete installation on a separate clean device
remain device checks described below.

Run from the repository root with the locked dependencies installed.

```powershell
python -B -m unittest discover -s tests -v
python -B main.py --self-test
python scripts/build_release.py
dist\Rajon_Tracker\Rajon_Tracker.exe --self-test
```

Tests use temporary profiles. Recording policy tests supply synthetic window
metadata and a fake encoder. Native encoder tests generate colored video frames,
encode MP4, and check that Qt can read the duration. They avoid capturing a real desktop.
UI tests exercise consent, trigger, clip finalization, pause/resume, exam finish,
archived projects, search, and background report saving.

## Remaining device checks

Real screen capture needs an interactive Windows desktop and a functioning graphics
capture backend. Check a short consented recording on the intended exam device,
including monitor selection, display scaling, and playback in its installed player.
The automated encoder test covers generated video input.

Foreground title sampling can miss short visits and unchanged titles. Actual URLs
and browser tab events need browser integration. Keyword flags request human review.
The default Google keyword ignores the browser's Google Chrome suffix.

Clips follow Windows account file permissions and are unencrypted. The app has no
separate teacher account. Screen recording is disabled by default and requires
per-session consent. Database backups hold metadata. Copy the recordings directory
separately to back up footage.

Unsigned packages require publisher signing and clean-device installation checks
before a public release. The MSIX helper generates a manifest from a publisher's
supplied identity. Store submission and certification require a separate release process.
