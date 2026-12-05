# Rajon Tracker: tracking mechanism and reuse report

**Assessment date:** 2026-11-10  
**Scope:** Static inspection of the current working tree, including tracking services, SQLite repository, startup, UI, settings, exporters, tests, dependency manifests, and architecture/release documents. This report describes executable source as inspected, not an installed binary or an assumed finished release. No private tracking database was opened. No live monitoring was started. Tests were read, not executed for this assessment.

## 1. Executive assessment

Rajon Tracker is a local Windows desktop time tracker built with Python, PySide6, Windows APIs accessed through ctypes, psutil, and SQLite. A user explicitly starts a project session. A Qt timer then samples the foreground application and window title approximately every second. Consecutive observations with the same title are represented by one activity interval. User inactivity triggers automatic pause. Reports aggregate stored intervals by application or inferred browser page title.

This is desktop focus tracking combined with explicit session timing and last-input idle detection. It does not use machine learning to determine attention, inspect network packets, integrate with browser history, or read actual URLs. AI-related activity is flagged with simple substring keywords. Neither focus nor recent input establishes productive work, identity, cheating, or actual reading comprehension.

The working tree is in a mixed implementation state: database/startup/report improvements exist, while the central tracker and dashboard still contain older logic. Documentation describing monotonic timing, bounded checkpoints, privacy enforcement, or asynchronous exports must not be taken as proof these features are operational.

## 2. Technologies and responsibilities

| Technology/component | Actual responsibility |
| --- | --- |
| Python | Coordinates state, native calls, timestamps, and persistence |
| PySide6 QObject/Signal/QTimer | Event loop, one-second tracking callbacks, UI notifications |
| ctypes + user32/kernel32 | Reads foreground HWND/title/PID and last-input timing |
| psutil.Process | Resolves a foreground PID to its executable name |
| SQLite/sqlite3 | Local projects, sessions, activity intervals, settings, backups |
| openpyxl | Three-sheet Excel reporting and formatting |
| fpdf2 + uharfbuzz | PDF layout and complex-script text shaping |
| PyInstaller | Desktop distribution; not a tracking technique |
| QLockFile | Startup guard against a second instance using the same profile |

Runtime versions pinned in requirements.txt include PySide6 6.10.2, psutil 7.2.2, openpyxl 3.1.5, fpdf2 2.8.7, Pillow 12.1.1, and uharfbuzz 0.56.2. These are repository pins, not a claim about the latest available versions.

## 3. Architecture and data flow

```mermaid
flowchart TD
    U[User selects project and starts] --> UI[PySide6 MainWindow]
    UI --> T[TrackerService state machine]
    T --> Q[QTimer every 1000 ms]
    Q --> I[Windows last-input sample]
    Q --> W[Windows foreground window sample]
    W --> P[psutil executable lookup]
    I --> T
    P --> T
    T --> DB[(SQLite: sessions and activity_logs)]
    T --> S[Qt signals: time, status, focus, idle]
    S --> UI
    DB --> A[SQL aggregation / report snapshot]
    A --> R[Excel and PDF reports]
```

The running tracker is a QObject in the desktop event loop, not a Windows service or separate collection daemon. The current implementation performs native sampling and SQLite calls synchronously from timer/UI callbacks. Slow database access or export work can delay sampling and repainting. A timer interval is a scheduling target, not a guaranteed measurement frequency.

The UI also refreshes usage/totals every five seconds. This refresh period is separate from the one-second foreground sampling period.

## 4. Startup and session workflow

main.py creates QApplication, applies the theme, configures logging/storage, and attempts a per-profile QLockFile. It initializes the database and calls interrupted-session recovery. First-time users see university/name onboarding and local-storage disclosure. Institution details are report metadata; they do not change the sensing algorithm or prove university affiliation.

The tracker stores in-memory fields including is_running, is_paused, session_id, project_id, start_timestamp, current_session_seconds, historical_project_seconds, current_log_id, current_window_title, and log_start_timestamp.

### Start

1. Reject a second session in the same TrackerService instance.
2. Create an Active session row for the chosen project.
3. Set the current timing origin using time.time(), or a supplied custom datetime.
4. Reset accumulated session and idle counters.
5. Read historical project duration.
6. Open the initial foreground activity interval.
7. Start QTimer at 1000 milliseconds and emit Active.

The repository also checks that the project is active, an exam is unfinished, and no Active/Paused/Idle session already exists. This adds persistence-level protection beyond UI button state. The query-and-insert approach is not a substitute for a database uniqueness invariant under arbitrary concurrent writers; the startup instance lock reduces normal desktop concurrency.

### Pause and resume

Pause accumulates the current elapsed chunk, stores Paused and its duration, closes the current activity interval, and emits Paused. QTimer remains scheduled, but its callback immediately returns while paused.

Resume resets the chunk origin to the current wall clock, writes Active, opens a new foreground interval, and emits Active. Manually paused time is excluded from active duration.

### Stop

Stop adds the final active chunk if needed, writes Completed with end time, duration and idle total, optionally writes a note in a separate transaction, closes the activity interval, stops the timer, and resets the visible time/status.

### Exam mode

Exam mode adds completion rules to the same tracking mechanism. The dashboard asks for confirmation, stops the session, then marks the exam completed. database.finish_session(..., finish_exam=True) can perform completion atomically, but the current tracker/UI path does not use it. Exam completion therefore still spans separate commits in that path. Exam mode is a workflow restriction, not tamper-resistant proctoring.

## 5. Foreground-window detection

services/window_monitor.py implements this pipeline:

1. GetForegroundWindow obtains the foreground window handle.
2. GetWindowTextLengthW sizes a Unicode buffer.
3. GetWindowTextW reads its caption.
4. GetWindowThreadProcessId returns the owning process identifier.
5. psutil.Process(pid).name() supplies the executable name.
6. Removing .exe and title-casing produces a friendly application label.

A sample is returned as `(app_name, process_name, window_title, website_domain)`.

No foreground handle produces four None values. A disappearing process is tolerated; other lookup exceptions are printed. There is no structured confidence, PID, executable path, HWND, or failure reason in the returned record.

The implementation currently does not declare explicit argtypes/restype for these ctypes functions. Pointer-sized handles and integer return types should be bound explicitly for reliable Windows x64 operation.

## 6. Browser/page inference

The executable-name allowlist covers Chrome, Edge, Firefox, Brave, and Opera. For these processes the code splits the caption on ` - `, removes the final piece, and rejoins the preceding pieces. With no separator it uses the whole caption.

Example:

```text
Foreground executable: chrome.exe
Window caption: Research notes - Google Chrome
Stored website_domain: Research notes
```

Despite its column name, website_domain normally contains page-title context, not a DNS domain or validated URL. Site names, page content titles, duplicated captions, localization, alternative browser branding, and changing document titles all affect the heuristic. A page named ChatGPT can trigger a keyword flag without demonstrating a visit to chatgpt.com.

Reuse this inexpensive technique when broad page context is sufficient. For actual URL attribution, implement an explicitly permissioned browser extension and a secured local communication channel. Store the evidence source and confidence separately; avoid relabeling inferred captions as verified URLs.

## 7. Interval-building algorithm

The tracker compares each sampled window_title with current_window_title. When they differ, it closes the previous interval and opens a new one. This is a form of run-length encoding over a sampled categorical stream: repeated identical observations are compressed into one time span.

```text
A, A, A, B, B, A
     becomes
interval A -> interval B -> interval A
```

Opening inserts metadata/start time into activity_logs. Closing calculates integer wall-clock seconds since log_start_timestamp and updates end_time/duration_seconds.

Consequences:

- Switching applications without changing the title may merge unrelated activities because process identity is not part of the comparison key.
- Fast switches between polls can disappear entirely.
- Timing boundaries are approximate and may be delayed by a busy event loop.
- Integer conversion truncates fractional seconds for each interval, causing cumulative undercount across many short intervals.
- The current open interval normally has zero persisted duration until it closes, so live summaries can lag even while the same application remains active.
- The initial record does not emit the same focus signal used on later changes, and the current UI focus handler is a no-op.

A stronger comparison key is `(process identity, normalized title, optional browser context)` with a documented normalization policy. PID reuse and identical process names must be considered if precise attribution is required.

## 8. Time accounting

The current elapsed display is:

```text
project display = historical saved seconds
                + accumulated current-session seconds
                + int(time.time() - current chunk start)
```

Pause and stop add the final term into the accumulated session value. Wall-clock timestamps use local datetime.now().isoformat(), without an explicit UTC offset.

Using real elapsed differences is better than adding one second per callback, because delayed callbacks do not automatically lose all intervening time. However, time.time() can move when the system clock changes and does not define a complete sleep/resume policy. A backwards adjustment can generate negative intervals; sleep can inflate work time. A custom start datetime can also backdate counted duration and should be restricted if auditability matters.

Recommended adaptation: use a monotonic clock for active elapsed measurements and UTC wall-clock timestamps for storage/audit boundaries. Handle OS suspend/resume explicitly, decide whether sleep is excluded, retain subsecond precision internally, and round once at presentation boundaries.

## 9. Idle detection and auto-pause

services/idle_monitor.py defines LASTINPUTINFO with cbSize and dwTime. GetLastInputInfo supplies the Windows last-input tick. The code subtracts it from GetTickCount and divides by 1000:

```text
idle_seconds = (current Windows tick - last-input tick) / 1000
```

This reads the age of the last keyboard/mouse input, not the contents of those inputs. The tracker reads idle_timeout_minutes from SQLite each active tick. The default is ten minutes; the settings dialog accepts 1–120 minutes.

When idle exceeds the threshold, the tracker computes:

```text
active_chunk = max(0, current_chunk_seconds - int(idle_seconds))
```

It adds that chunk to session active time, accumulates the sampled idle duration, writes Idle, closes activity, emits an idle signal, and asks whether to resume. This policy retroactively removes the entire no-input period once the threshold is crossed, rather than removing only the excess above the threshold.

Important inconsistencies:

- Activity closing still uses the full wall-clock interval, so activity time includes the idle portion that session time removes.
- Additional time waiting at the idle prompt is not accumulated into idle_seconds.
- GetTickCount/LASTINPUTINFO wraparound and signed return interpretation are not handled explicitly.
- A failed GetLastInputInfo returns zero idle, silently treating unavailable measurement like recent input.
- Passive reading or watching a lecture can be marked idle despite real engagement.

A reusable design should return measurement availability separately, use wrap-safe arithmetic, and end activity at the same last-active boundary used for session accounting.

## 10. Storage model, recovery, and aggregation

| Table | Role |
| --- | --- |
| projects | Name, description, mode, exam completion, active/archive flag |
| sessions | Project/task references, start/end, duration, idle duration, status, note, checkpoint timestamp |
| activity_logs | Session reference, application/process/title/page context, interval timestamps and duration |
| settings | String-valued preferences and profile metadata |
| task_types | Task classification; current sessions use the General sentinel ID 0 |
| project_files | Associated file metadata; not automatic file-content tracking |

Connections enable foreign keys and a five-second busy timeout. Schema updates add missing project mode/exam fields and session checkpoint_at, and create the default task type for old rows. These are additive migrations, not a complete versioned migration framework.

The repository contains backup, batched totals, settings transactions, interrupted-session recovery, and atomic finish-session helpers. Startup invokes recovery. However, TrackerService does not implement the checkpoint/current_elapsed_seconds/project_total_seconds methods expected by newer tests and design documents, nor does it periodically persist running duration. Recovery can preserve previously written values but cannot reconstruct unpersisted work. A crash during a long Active interval can therefore lose most of that session's time.

Usage queries join activity_logs to sessions, group by:

```sql
COALESCE(NULLIF(website_domain, ''), app_name, process_name)
```

and sum duration_seconds in descending order. Percentage share uses the sum of activity durations as its denominator, not session active duration. Those denominators can differ due to idle bugs, missing/open intervals, unavailable samples, and rounding.

get_today_usage selects intervals whose start_time is after local midnight. It does not split an interval spanning midnight, so it is not an exact calendar-day allocator.

## 11. Reporting and keyword classification

Exports read project/session/log/settings data inside a read transaction for a consistent stored snapshot. Excel includes Sessions, Activity Summary, and Activity Logs. User/captured strings are explicitly stored as text cells to avoid formula interpretation. PDF uses installed Windows Segoe UI fonts, optional Nirmala fallback, and HarfBuzz shaping. Long PDF cells are shortened; Excel retains recorded text subject to spreadsheet limits.

Both formats use a temporary destination file followed by os.replace, reducing the chance of leaving a partial final report after failure. Snapshot consistency does not make unpersisted live activity appear in the report.

AI-related highlighting is case-insensitive substring matching for names such as chatgpt, grok, gemini, claude, deepseek, copilot, openai, anthropic, and meta.ai. There is no trained classifier, confidence score, behavioral model, or fraud-detection algorithm. False positives and missed tools are expected. The dashboard and exporter maintain separate keyword lists, which can drift.

The current dashboard calls exporters synchronously and favors the active project over the selected one. Its exports do not force a live checkpoint. Asynchronous workers and selected-project behavior appear in the intended design, not the current inspected UI implementation.

## 12. Privacy and evidence boundaries

The inspected tracking modules contain no network upload mechanism, screenshots, keylogging, audio capture, packet inspection, browser-history access, or document-content reader. Captions themselves can still contain sensitive information. SQLite is ordinary local storage without application-level encryption.

A significant current gap is that onboarding/settings save record_activity, but TrackerService never reads it. Disabling recording in the UI therefore does not enforce the promised collector behavior in the inspected tracker. This should be fixed before relying on the privacy control.

University/name settings personalize reports; they do not authenticate people or institutions. The system is user-controllable, locally editable, and lacks signatures or tamper-evident records. It is unsuitable as authoritative examination evidence or employee surveillance evidence without a separate, carefully scoped security design.

## 13. Priority findings

| Priority | Finding | Effect / recommended correction |
| --- | --- | --- |
| Critical for privacy | record_activity is not enforced | Gate capture at the service boundary and close any open interval when disabled |
| High | No periodic tracker checkpoints | Crash recovery loses unpersisted work; save bounded progress atomically |
| High | Wall-clock elapsed arithmetic | Clock adjustments/sleep distort time; separate monotonic elapsed and wall timestamps |
| High | Idle activity/session mismatch | Reports disagree; use one active-time boundary for both |
| High | Database totals now include all statuses, old UI adds current accumulated time | Paused/idle duration may be double counted in the dashboard |
| High | Exam finish helper not integrated | Separate commits permit inconsistent completion after failure |
| Medium | Title-only change key | Different applications with identical captions can merge |
| Medium | Native function signatures not declared | Windows x64 and tick-counter correctness risks |
| Medium | Open intervals remain uncounted until close | Stale live activity/report totals |
| Medium | UI/native/DB/export all synchronous | Delayed polling and freezes under slow work |
| Medium | Tests describe absent tracker APIs | Presence of tests does not establish passing integrated behavior |
| Low/semantic | website_domain stores captions | Rename or expose provenance to avoid overstating accuracy |

These findings are based on source tracing. No performance benchmark, installer validation, complete test run, or live Windows timing experiment was performed for this report.

## 14. How to adapt the approach

### A. Lightweight desktop focus tracker

Keep explicit user sessions, local SQLite storage, foreground-window polling, and interval compression. Put OS access behind an adapter returning a typed sample with PID/process/title, observed timestamp, source, and availability. Keep timer transitions in a separate testable service. Let UI widgets display state rather than recalculate totals.

### B. More accurate foreground attribution

Use native foreground-change notifications where appropriate, with a low-frequency polling fallback. Queue observations to a single state-machine owner, debounce rapid title changes deliberately, and measure event delivery delays. Event-driven observation can reduce polling work but still needs lifecycle, missed-event, and platform testing.

### C. Website analytics with verified domains

Add an opt-in browser extension that sends active-tab URL/domain observations over authenticated local IPC. Validate message origin and schema. Record only the minimum needed domain where possible; full URLs can expose credentials or private query values. Keep desktop-title context distinct from extension-verified URLs.

### D. Cross-platform trackers

Define separate platform providers rather than importing Windows ctypes globally. macOS and Linux desktops need their own permission models and APIs; Wayland may restrict global foreground information. Publish a capability matrix and fall back to manual timers when global observation is unavailable.

### E. Team/cloud reporting

Retain offline capture but add a bounded append-only upload queue, event IDs, retries with backoff, idempotent server ingestion, authenticated users, authorization, encryption in transit, retention rules, and explicit consent. Separate capture, synchronization, and analytics so network outages cannot block local timing. None of these cloud capabilities currently exists in this project.

## 15. Suggested reusable state and algorithm

Use explicit Stopped, Active, Paused, IdlePaused, and Interrupted states. Preserve a single authoritative accumulator. Illustrative pseudocode below is a proposed design, not the current implementation:

```text
on observation(sample):
    validate sample and clock availability
    determine elapsed delta from monotonic clock
    apply idle/suspend policy to determine active portion
    attribute only that active portion to the prior activity identity
    accumulate session active time
    if identity changed: close prior interval and open next interval
    if checkpoint deadline reached:
        commit session progress and current interval progress together
    publish immutable view of state to UI

on pause/stop:
    process final observation
    persist the transition atomically
    stop attribution until resumed
```

For an idle grace period that retroactively subtracts inactivity, checkpoints need a correction policy: tentative idle-tail time must either remain uncommitted or be reconciled consistently across both session and activity records. Simply subtracting the full idle age from the latest checkpoint chunk is incorrect if inactivity began before that chunk.

Define these invariants first:

1. Session duration never decreases except through a deliberate documented idle-tail correction.
2. Paused and suspended time follow the published policy and are not silently counted as active work.
3. Persisted activity active time never exceeds session active time through inconsistent boundary handling.
4. A session's saved contribution is counted exactly once in project totals.
5. Completed exams cannot reopen through any public repository API.
6. Turning recording off stops collection immediately while allowing time-only sessions.
7. Repeating a checkpoint or recovery operation does not duplicate duration.

## 16. Verification strategy for reuse

Inject fake monotonic/wall clocks, idle samples, and foreground providers; use real temporary SQLite databases. Test normal start/pause/resume/stop, same-title app switches, subsecond transitions, missing process permissions, failed idle reads, clock jumps, suspend/resume, midnight boundaries, long open intervals, interrupted writes, repeated recovery, toggling privacy settings, and atomic exam completion.

Also test controlled native Windows samples on a clean machine; fake-provider unit tests cannot prove native ABI correctness or real idle behavior. Compare aggregate session and activity time against a hand-derived timeline. Run UI and export work under delay to measure sampling gaps. Use synthetic titles in all diagnostic artifacts.

## 17. Source navigation

- `services/tracker.py`: session lifecycle, polling callback, interval rotation, idle auto-pause.
- `services/window_monitor.py`: HWND/title/PID collection, process lookup, browser-caption heuristic.
- `services/idle_monitor.py`: LASTINPUTINFO and Windows tick subtraction.
- `database.py`: schema, session guards, aggregation, recovery, backup, atomic completion helper.
- `ui/main_window.py`: timer controls, duplicate total arithmetic, five-second refresh, exam/report flow.
- `ui/dialogs.py`: profile/idle/privacy settings and onboarding.
- `config.py`: local storage paths, defaults, dependency-independent identity.
- `main.py`, `services/runtime.py`: instance lock, initialization/recovery, logging, setup suggestions.
- `services/exporter.py`: snapshots, summaries, keyword flags, Unicode reporting, atomic outputs.
- `tests/test_core.py`: intended migration/timing invariants, including tracker methods currently absent.
- `docs/RELEASE_DESIGN.md`, `docs/ARCHITECTURE.md`: intended architecture; verify each claim against source before reusing it as a specification of shipped behavior.

## Conclusion

The reusable core idea is simple and useful: combine explicit work sessions with OS foreground observations, last-input idle estimation, interval compression, and local SQL aggregation. Its value is low-cost contextual time reporting. Accurate accounting, privacy enforcement, crash durability, native API correctness, and honest evidence labels require additional care. Reuse the architectural pattern, but resolve the listed implementation gaps before treating this working tree as a reliable production tracking engine.
