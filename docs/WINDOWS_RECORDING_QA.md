# Windows recording hotfix acceptance (1.2.1)

Use a separate test profile with synthetic/non-sensitive screen contents. The
automated suite exercises real software H.264 encoding/decoding, pipe shutdown,
repeat recording, startup errors, legacy MPEG-4 conversion and existing database,
export, installer and consent policies. A green CI run is not an interactive
desktop capture test.

1. Close the old app; back up the SQLite database and recordings separately.
2. Start the hotfix in a fresh test profile. Normal tracking, Excel and PDF must still work.
3. Enable activity recording and exam clips; use Notepad as a test keyword.
4. Start an exam, select a display and explicitly consent. Verify the visible indicator.
5. Open Notepad on the selected display with non-sensitive text for at least five seconds.
6. Press Stop monitoring, wait for Ready, then Play clip in the Windows default player.
   It must open without the mp4v error. Repeat at least three times in fresh exam sessions.
7. Test pause/resume, finish exam, and opt-out during capture. No new frames may be
   acquired after stopping; no new clips without a new consented session.
8. Test a second monitor at mixed DPI, monitor unplug, sleep, low disk space, and
   an invalid encoder installation. Failures must be visible and leave the timer
   and database usable. Never fall back to an unselected display.
9. Review an old mp4v file; use Convert clip and play the result. On cancellation,
   failure or an open-file lock, the original must remain.
10. Test the packaged EXE on a clean offline Windows 11 x64 PC and review
    dependency redistribution/source obligations before public release.

Known limits: capture uses selected-screen Qt snapshots on the GUI thread;
native screen grabbing, mixed DPI, Windows playback and graphics drivers require
real device validation. Dropped frames reduce encoded duration under load.
Clips are not encrypted; title keywords are review hints, not proof; there is
no separate teacher login or verified browser URL. The installer remains unsigned.
