# Rajon Tracker

Rajon Tracker is an offline Windows desktop app for tracking time on projects and exams. It stores sessions and optional activity details in a local SQLite database and exports project reports to Excel or PDF.

**Version 1.2.1 recording-fix candidate · Windows 11 x64**

## Features

- Organize regular projects and one-session exam projects in a searchable dashboard.
- Start, pause, resume, and finish a timer. The app pauses after inactivity and saves progress periodically for recovery after an interruption.
- Choose whether to record the foreground application and window title during active sessions.
- Export session history and recorded activity with your university or organization name.

Browser context comes from window titles. Exam mode provides a timed workflow, and AI-related highlights reflect keyword matches in activity records.

## Run on Windows

Install 64-bit Python 3.13 and run these commands in PowerShell.

```powershell
git clone --branch fix/windows-recording-h264 --single-branch https://github.com/AzizulHakim00/Ragon-Tracker.git
cd Ragon-Tracker
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe main.py
```

On first launch, enter your university or organization, or use `Independent`. You can change your profile and activity recording settings later. After installation, the app runs offline.

## Repository layout

| Path | Contents |
| --- | --- |
| `main.py`, `config.py`, `database.py` | App entry point, settings, and SQLite storage |
| `ui/`, `assets/` | Windows, dialogs, styles, and icons |
| `services/` | Session tracking, idle detection, foreground monitoring, and report export |
| `scripts/`, `installers/windows/`, `Rajon_Tracker.spec` | Source archiving, Windows installer source, and PyInstaller configuration |
| `tests/`, `.github/workflows/` | Regression tests and Windows CI configuration |
| `docs/` | Architecture, privacy, and release notes |

## Checks and packaging

Run the isolated startup check after installing dependencies.

```powershell
.\.venv\Scripts\python.exe -B main.py --self-test
```

Run regression tests and build the portable Windows ZIP and per-user setup.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/build_release.py
```

Build outputs and checksums are in `dist/`. Extract the complete portable ZIP before opening `Rajon_Tracker.exe`. Keep its `_internal` folder next to the executable.

## Automatic exam clips

In Settings, enable activity recording and automatic exam clips. Choose comma-separated trigger keywords, a clip tail between 5 and 120 seconds, a storage budget, and a retention period. The defaults are 30 seconds, 512 MB, and 7 days.

Starting an exam asks the student to select a screen and accept recording for that session. The selected entire screen can include other windows and notifications. The floating status indicator stays visible while monitoring is armed or a clip is saving. Its Stop monitoring button revokes monitoring and writes an event in the history.

Foreground app names and window titles are sampled about once per second. A keyword match starts a silent H.264/AVC MP4 clip using the selected screen and a separate bundled software encoder. No encoder download is required after installation. Continued matches extend it up to 120 seconds. Continued matching after that can start another clip. Exam recordings lists events across active and archived projects, with playback, failure details, consent time, and clip deletion. Excel and PDF include event metadata. If Windows rejects a legacy mp4v clip, select it in Exam recordings and use **Convert clip**. The original is replaced only after successful H.264 conversion; copy it first if you need an exact archive. Failed conversions leave the original untouched.

Clips are local under `%LOCALAPPDATA%\Rajon Tracker\recordings`. Expired clips are removed when a monitored session next starts, while event metadata remains. The storage budget is checked once per second and encoder buffering can briefly exceed it. Slow encoders drop frames instead of growing an unbounded queue; saved clip duration reflects frames actually encoded. SQLite backups contain metadata. Copy the recordings folder separately to back up videos.

Detection uses foreground titles and executable names. Browser tabs with unchanged titles and actual URLs require browser integration. Flags are review items. Local file access follows Windows account permissions. The app has no separate teacher login.

See [feature validation and remaining checks](docs/FEATURE_VALIDATION.md).

## Local data

The app stores its database, diagnostic logs, and default exports under `%LOCALAPPDATA%\Rajon Tracker`. Use Settings to turn off foreground activity recording or create a database backup. Set `RAJON_TRACKER_DATA_DIR` to use a separate profile for development. The startup self-test uses a temporary profile.

Read the [privacy information](docs/PRIVACY.md) for details on window titles, report contents, and data retention.

## Project documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)

A public license for the application source has yet to be selected. The files in `licenses/` cover third-party components listed in the notices.
