# Rajon Tracker

Rajon Tracker is an offline Windows desktop app for tracking time on projects and exams. It stores sessions and optional activity details in a local SQLite database and exports project reports to Excel or PDF.

**Version 1.1.0 release candidate · Windows 11 x64**

## Features

- Organize regular projects and one-session exam projects in a searchable dashboard.
- Start, pause, resume, and finish a timer. The app pauses after inactivity and saves progress periodically for recovery after an interruption.
- Choose whether to record the foreground application and window title during active sessions.
- Export session history and recorded activity with your university or organization name.

Browser context comes from window titles. Exam mode provides a timed workflow, and AI-related highlights reflect keyword matches in activity records.

## Run on Windows

Install 64-bit Python 3.13 and run these commands in PowerShell.

```powershell
git clone https://github.com/AzizulHakim00/Ragon-Tracker.git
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

The archive includes the Windows workflow, packaging tests, and PyInstaller specs. Completing the full test suite and automated release build requires `scripts/build_release.py` and `scripts/build_msix.py`, which are missing from the supplied source. See the [release checklist](docs/RELEASE_CHECKLIST.md) for the intended packaging steps.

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
