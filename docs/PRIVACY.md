# Rajon Tracker privacy information

Rajon Tracker works locally on your Windows computer. It does not create an online
account, send telemetry, upload activity, or connect to a university server.

## Information stored

- University/organization name and optional display name entered in setup/settings.
- Project names, descriptions, normal/exam mode, session timestamps, active time,
  idle time, completion state, and optional session notes.
- When activity recording is enabled and a timer is running: the foreground app's
  process name and window title. For browsers, the title is used as page context;
  Rajon Tracker does not inspect browser history or retrieve the actual page URL.
- Local diagnostic logs for application errors.

Window titles may contain document names, search terms, or other sensitive text.
The app does not record keystrokes, take screenshots, record audio, or read document
contents. Idle detection asks Windows how long ago input occurred; it does not
record the input itself. Recording stops when the timer is paused or stopped.

## Your controls

Review the first-run disclosure before starting. Turn off activity recording in
Settings to use timers without saving foreground titles. You can change your
institution/name, export a selected project's records, back up the database, or
archive a project. Archiving retains its history. Do not share exported reports unless you intend
to share the information they contain. Keyword flags for AI-related names are
heuristics, not proof of use or misconduct.

## Storage and retention

Data is stored in `%LOCALAPPDATA%\Rajon Tracker\rajon_tracker.db` and is not
encrypted by the application. Protect your Windows account and backups. Diagnostic
logs rotate under the `logs` subfolder. Your projects stay until you erase the local data;
upgrades and uninstall preserve them. After closing the app, you may remove the
Rajon Tracker data folder to erase its local data. Reports and backups saved to
other folders must be removed separately. Test/development runs can override the
data location with `RAJON_TRACKER_DATA_DIR`.

## Distribution and contact

Windows/Microsoft Store may process download, installation, and account information
under their own policies. This document describes the app itself. Before public
release, the publisher must host this policy at a stable public HTTPS URL and add
their real contact details to the Store listing and support documentation. No
contact address or university affiliation has been invented for this release.
