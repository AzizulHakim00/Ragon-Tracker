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
The app can also capture screen video in an exam session after the student selects
a screen and explicitly accepts that session's recording disclosure. Clips contain
the entire selected screen, which can include notifications and other windows.
A floating monitoring indicator stays visible, with a Stop monitoring control.
Pausing or stopping the session stops capture. Stopping monitoring is retained as
an event. Audio capture is disabled. Screen frames are passed to a local software encoder process over a bounded pipe; it cannot acquire further screen pixels when the app stops sending them. No video is uploaded. Idle detection reads the age of the last input.

## Your controls

Review the first-run disclosure before starting. Turn off activity recording in
Settings to use timers without saving foreground titles or triggering clips. You can change your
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

Exam clips are stored in the `recordings` subfolder. A seven-day retention policy
is the default and can be changed in Settings. Expired clips are removed when a
monitored exam session starts. Their event metadata stays in SQLite. The event list
supports deleting individual clips. Database backups include metadata, while video
files need a separate copy. Access follows Windows account permissions.

## Distribution and contact

Windows/Microsoft Store may process download, installation, and account information
under their own policies. This document describes the app itself. Before public
release, the publisher must host this policy at a stable public HTTPS URL and add
their real contact details to the Store listing and support documentation. No
contact address or university affiliation has been invented for this release.
