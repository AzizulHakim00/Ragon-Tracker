# Rajon Tracker - Windows Time Management & Workflow Tracker

## Product + UI + Technical Specification

**Software Name:** Rajon Tracker

This document is a ready-to-use specification you can paste into VS Code, Codex, Cursor, Antigravity, or any AI coding assistant to build **Rajon Tracker**.

---

## 1. Project Overview

Build **Rajon Tracker**, a **local, offline Windows desktop application** for:

- time management
- work session tracking
- workflow tracking
- active application tracking
- active website/document tracking
- project-based time logging
- task-type-based time logging
- local database storage
- Excel report export (`.xlsx`)

The application must run on a **local Windows machine** and be distributable as an **`.exe` desktop app**.

Primary app branding:

- **App Name:** `Rajon Tracker`
- **Suggested Window Title:** `Rajon Tracker - Workflow & Time Tracker Dashboard`
- **Suggested Product Tagline:** `Manage time, projects, and workflow locally`

The UI should follow the visual style of the provided dashboard image:

- large center timer
- project and task selection on the left
- start/pause/stop controls on the right
- current focus section
- live usage breakdown section
- settings button
- Excel export button

---

## 2. Main Goals

1. Provide a **simple one-screen dashboard** for daily work tracking.
2. Allow the user to assign time to a **Project** and **Task Type**.
3. Show a **live timer** in the center of the app.
4. Detect and display:
   - current active application
   - current document/window title
   - current website/domain when possible
5. Save all data into a **local database**.
6. Automatically **pause the timer after 10 minutes of inactivity**.
7. Export reports to **Excel (`.xlsx`)**.
8. Support multiple projects over time, while allowing **only one active running timer at a time**.

---

## 3. Recommended Tech Stack

### Preferred Stack

- **Language:** C#
- **Desktop Framework:** WPF
- **Database:** SQLite
- **Excel Export:** ClosedXML or OpenXML SDK
- **Packaging:** Windows `.exe` build
- **Architecture Pattern:** MVVM

### Why this stack

- Best fit for a Windows-native desktop application
- Easy access to Windows APIs for idle detection and active window tracking
- Lightweight local database support with SQLite
- Easy to package for local installation
- Good performance for a dashboard-style app

### Acceptable Alternate Stack

If you prefer JavaScript:

- Electron + SQLite

If you prefer Python:

- PySide6 / PyQt + SQLite + openpyxl

**Recommendation:** use **C# WPF + SQLite** for the cleanest Windows-native result.

---

## 4. UI Design Specification

Brand the full user interface as **Rajon Tracker**. The design should feel like a modern Windows productivity dashboard with clean spacing, rounded cards, and strong readability.

## 4.1 Main Window Layout

Use a **single dashboard window** with three major zones:

1. **Top Control Center**
2. **Middle Activity Dashboard**
3. **Bottom Actions Area**

Suggested window size:

- Width: `1280-1400px`
- Height: `760-900px`
- Resizable: Yes
- Minimum size: `1100x700`

---

## 4.2 Top Control Center

This section matches the design in the screenshot.

### Left Side: Project and Task Selection

Controls:

- **Project Dropdown**
  - Example: `Blue Corridor Project`
  - Include an option: `Add New Project...`
- **Task Type Dropdown**
  - Example: `Design`
  - Task types should be customizable from settings

### Center: Main Timer

A large digital timer in the middle.

Format:

- `HH:MM:SS`
- Example: `01:23:45`

Under the timer show:

- `Active` with green dot when running
- `Paused` with yellow dot when paused
- `Idle / Auto-paused` with red dot when system inactivity is detected

### Right Side: Timer Controls

Buttons:

- **Start**
- **Pause**
- **Stop & Save**

Button behaviors:

- **Start**: begins tracking for selected project + task type
- **Pause**: pauses current running timer without saving final session
- **Stop & Save**: ends the session and saves it to the database

### Visual Style

- Dark blue/charcoal top panel
- Rounded corners
- Large white timer text
- Green / blue / red action buttons
- Modern Windows dashboard look

---

## 4.3 Middle Dashboard

Split the middle section into two panels.

### Left Panel: Current Focus

Display live information about what the user is currently working on.

Fields:

- **Active Application**
  - Example: `Figma`
- **Application Icon** if available
- **Active Document / Window Title**
  - Example: `wireframes.fig`
- **Browser Site / Domain** when available
  - Example: `stackoverflow.com`

Notes:

- For desktop apps, show process name + window title
- For browsers, at minimum show browser app name + page title
- If exact URL/domain is not available, store the page title and browser name

### Right Panel: Today's Usage Breakdown

A scrollable grid/table with columns:

- `App / Website Name`
- `Time Spent`
- `% of Total`

Example rows:

- Figma — 2h 15m — 45%
- Google Chrome — 1h 30m — 30%
- Slack — 30m — 10%
- VS Code — 15m — 5%

Optional additions:

- sortable columns
- grouping by app or website
- filter for Today / This Week / This Month

---

## 4.4 Bottom Actions Area

### Left Side: Settings & Preferences Button

Open a settings popup or side modal.

Settings should include:

- idle timeout minutes
- project management
- task type management
- startup behavior
- export folder location
- theme preference (optional)

### Right Side: Download Excel Report Button

Large button:

- `Download Excel Report (.xlsx)`

Clicking this button should:

1. Read data from the local database
2. Generate an `.xlsx` file
3. Save it to a selected folder or default export folder
4. Show success message with file path

---

## 4.5 Suggested Wireframe

```text
+--------------------------------------------------------------------------------------------------+
| Project [dropdown]   Task Type [dropdown]                     Control Center                     |
| Add New Project...                                            01:23:45                           |
|                                                               HH:MM:SS                           |
|                                                               ● Active                            |
|                                                                          [Start] [Pause] [Stop] |
+--------------------------------------------------------------------------------------------------+
|                                      Live Activity Feed                                            |
|                                                                                                  |
| Current Focus                           | Today's Usage Breakdown                                 |
| -------------------------------------- | ------------------------------------------------------- |
| Active Application: Figma              | App/Website Name | Time Spent | % of Total             |
| Active Document: wireframes.fig        | Figma            | 2h 15m     | 45%                    |
| Browser Site: stackoverflow.com        | Chrome           | 1h 30m     | 30%                    |
|                                        | Slack            | 30m        | 10%                    |
|                                        | VS Code          | 15m        | 5%                     |
|                                        | ...              | ...        | ...                    |
+--------------------------------------------------------------------------------------------------+
| [Settings & Preferences]                                      [Download Excel Report (.xlsx)]    |
+--------------------------------------------------------------------------------------------------+
```

---

## 5. Functional Requirements

## FR-01 Project Management

The system must allow the user to:

- create a project
- rename a project
- archive or delete a project
- choose a project before starting a timer

Fields for a project:

- `ProjectId`
- `ProjectName`
- `Description` (optional)
- `IsActive`
- `CreatedAt`

---

## FR-02 Task Type Management

The system must allow the user to:

- create task types
- edit task types
- delete task types
- choose a task type before starting a timer

Example task types:

- Design
- Coding
- Meeting
- Research
- Testing
- Documentation

---

## FR-03 Timer Control

The system must allow:

- start timer
- pause timer
- resume timer
- stop and save session

Rules:

- only one active timer may run at a time
- timer must be tied to the selected project and task type
- timer should continue accurately unless paused or auto-paused
- stop must save the completed session to local database

---

## FR-04 Active Application Tracking

While the timer is running, the system must monitor the active foreground window.

Capture:

- process/application name
- window title
- executable name if needed
- start timestamp of focus
- end timestamp of focus
- related timer session id

Polling frequency:

- every `2-5 seconds` is acceptable for MVP

Store aggregated usage per session and optionally raw focus events.

---

## FR-05 Website Tracking

When a browser is the active application, the app should capture the website being used.

### MVP

Capture:

- browser name
- window title
- page title if available

### Better Version

Try to extract domain/site name such as:

- `google.com`
- `github.com`
- `stackoverflow.com`

### Important Implementation Note

A Windows desktop app may not always access the exact browser URL directly for all browsers without extra integration.

Therefore, the implementation should follow this fallback order:

1. exact domain/URL if available
2. page title + browser name
3. browser process name only

---

## FR-06 Current Focus Panel

The UI must show live values for:

- current application
- current document/window title
- current website/domain if available
- current status (active, paused, idle)

This panel should refresh while the timer is running.

---

## FR-07 Idle Detection and Auto Pause

The system must detect user inactivity.

Default behavior:

- if there is **no mouse movement for 10 minutes**, the running timer must automatically pause

Recommended practical behavior:

- detect no mouse or keyboard input for 10 minutes
- make this timeout configurable in settings

Behavior when idle threshold is reached:

1. active timer changes to `Idle / Auto-paused`
2. timer stops counting
3. idle event is saved in database
4. optional toast/notification is shown

Behavior when user returns:

Show a prompt:

- `You were inactive for 10 minutes. Resume timer or keep paused?`

Buttons:

- `Resume`
- `Keep Paused`

---

## FR-08 Local Database

The application must work fully offline using a local database.

Recommended:

- SQLite file stored in local app data folder

Example path:

- `%LocalAppData%/Rajon Tracker/rajon_tracker.db`

Requirements:

- all projects saved locally
- all task types saved locally
- all sessions saved locally
- all focus/app usage records saved locally
- all settings saved locally

No cloud sync required for MVP.

---

## FR-09 Excel Export

The application must export time and activity data to `.xlsx`.

Export options:

- today
- this week
- this month
- custom date range

Suggested Excel sheets:

1. `Summary`
2. `Sessions`
3. `Activity Log`
4. `Projects`
5. `Task Types`

### Summary Sheet

Columns:

- date
- total tracked time
- total active time
- total paused time
- total idle time

### Sessions Sheet

Columns:

- session id
- project
- task type
- start time
- end time
- duration
- status
- notes (optional)

### Activity Log Sheet

Columns:

- timestamp start
- timestamp end
- app name
- window title
- website/domain
- duration
- linked session id

---

## FR-10 Daily / Weekly Reporting in UI

The dashboard should show a summary of usage for the selected date range.

Minimum dashboard scope:

- Today

Optional scopes:

- This Week
- This Month
- Custom Range

---

## FR-11 Session Notes (Optional but Recommended)

Allow the user to add a short note before stopping and saving a session.

Example:

- `Homepage wireframe update`
- `Bug fixing for report export`

---

## FR-12 Settings Panel

Settings should allow:

- change idle timeout (default `10 minutes`)
- manage projects
- manage task types
- choose export folder
- enable/disable start on Windows startup
- enable/disable minimize to tray
- choose polling interval for activity tracking

---

## 6. Non-Functional Requirements

- Windows-first desktop app
- local/offline operation
- low CPU usage while monitoring activity
- stable timer accuracy
- readable UI at 100%, 125%, and 150% scaling
- clean modern interface
- no dependency on internet connection
- all user data remains local unless user exports files manually

---

## 7. Database Design

Use SQLite.

## 7.1 Tables

### `projects`

```sql
CREATE TABLE projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT
);
```

### `task_types`

```sql
CREATE TABLE task_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT
);
```

### `sessions`

```sql
CREATE TABLE sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    task_type_id INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    is_auto_paused INTEGER NOT NULL DEFAULT 0,
    idle_seconds INTEGER NOT NULL DEFAULT 0,
    note TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id),
    FOREIGN KEY(task_type_id) REFERENCES task_types(id)
);
```

### `activity_logs`

```sql
CREATE TABLE activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    app_name TEXT,
    process_name TEXT,
    window_title TEXT,
    website_domain TEXT,
    activity_type TEXT,
    start_time TEXT NOT NULL,
    end_time TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(session_id) REFERENCES sessions(id)
);
```

### `settings`

```sql
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

---

## 7.2 Important Settings Keys

Examples:

- `idle_timeout_minutes`
- `export_folder`
- `start_with_windows`
- `minimize_to_tray`
- `activity_poll_seconds`
- `theme`

---

## 8. Application Modules

Recommended modules:

### 1. UI Layer

Responsible for:

- dashboard
- settings window
- project management dialog
- task type management dialog
- export dialog

### 2. Timer Service

Responsible for:

- start / pause / resume / stop
- elapsed time updates
- session state handling

### 3. Activity Monitoring Service

Responsible for:

- detecting foreground application
- reading window title
- grouping focus time blocks
- saving activity logs

### 4. Idle Detection Service

Responsible for:

- checking last input time
- detecting inactivity threshold
- auto-pausing running timer
- triggering return-from-idle dialog

### 5. Database Service

Responsible for:

- SQLite connection
- migrations
- CRUD operations
- transaction handling

### 6. Export Service

Responsible for:

- reading reporting data
- building Excel workbook
- saving `.xlsx` file

### 7. Settings Service

Responsible for:

- loading and saving app settings
- applying idle timeout and export folder preferences

---

## 9. Windows API / System Integration Notes

For a Windows-native implementation, the following APIs or equivalents will likely be needed:

### Active Window Detection

Use Windows APIs similar to:

- `GetForegroundWindow`
- `GetWindowText`
- `GetWindowThreadProcessId`

Purpose:

- identify the currently active window
- get window title
- map active window to a process/application

### Idle Detection

Use Windows idle input detection similar to:

- `GetLastInputInfo`

Purpose:

- determine how long since last user interaction
- auto-pause timer after configured idle time

---

## 10. Core User Flows

## Flow A: Start a Work Session

1. Open app
2. Select project
3. Select task type
4. Click `Start`
5. Timer begins
6. Current focus panel begins updating
7. Activity logs start recording

## Flow B: Pause and Resume

1. Click `Pause`
2. Timer stops counting
3. Session remains open
4. Click `Start` or `Resume`
5. Timer continues

## Flow C: Stop and Save

1. Click `Stop & Save`
2. Optional note dialog appears
3. Session end time is stored
4. Duration is calculated
5. Session and activity logs are saved

## Flow D: Auto Pause on Idle

1. User stops using mouse for 10 minutes
2. App detects inactivity
3. Timer changes to `Idle / Auto-paused`
4. Counting stops
5. Return prompt appears when user comes back

## Flow E: Excel Export

1. Click `Download Excel Report (.xlsx)`
2. Select date range or use default range
3. Generate workbook
4. Save file locally
5. Show success message

---

## 11. Dashboard Data Logic

## 11.1 Current Focus Panel

Display from latest active monitoring event:

- application name
- window title
- website/domain if detected

## 11.2 Usage Breakdown Table

Aggregate activity logs for the selected day.

Group by:

- `website_domain` if available
- otherwise `app_name`

Calculate:

- total seconds
- formatted duration
- percentage of total tracked time

Sort by:

- highest duration first

---

## 12. Validation Rules

- user cannot start timer without selecting a project
- user cannot start timer without selecting a task type
- only one active session at a time
- stop button disabled if no active session
- pause button disabled if timer not running
- export should handle empty data gracefully
- deleted projects should not remove historical session data

---

## 13. Edge Cases to Handle

1. **PC Sleep / Hibernate**
   - app should not incorrectly count sleep time as work time

2. **Unexpected App Close / Crash**
   - on next startup, detect unfinished session and ask user whether to recover or discard it

3. **Browser Title Changes Quickly**
   - prevent writing duplicate logs every second when title remains unchanged

4. **User Changes Project Mid-Session**
   - ask whether to stop current session and start a new one

5. **Idle Then Resume**
   - do not count idle time in active session duration unless explicitly configured

6. **Empty Export Range**
   - generate file with headers and message like `No data for selected period`

---

## 14. Suggested Folder Structure (C# WPF)

```text
Rajon Tracker/
├─ App.xaml
├─ App.xaml.cs
├─ MainWindow.xaml
├─ MainWindow.xaml.cs
├─ Models/
│  ├─ Project.cs
│  ├─ TaskType.cs
│  ├─ SessionEntry.cs
│  ├─ ActivityLog.cs
│  └─ SettingItem.cs
├─ ViewModels/
│  ├─ MainViewModel.cs
│  ├─ SettingsViewModel.cs
│  ├─ ProjectManagementViewModel.cs
│  └─ ExportViewModel.cs
├─ Views/
│  ├─ DashboardView.xaml
│  ├─ SettingsView.xaml
│  ├─ ProjectDialog.xaml
│  └─ TaskTypeDialog.xaml
├─ Services/
│  ├─ TimerService.cs
│  ├─ IdleDetectionService.cs
│  ├─ ActivityTrackingService.cs
│  ├─ DatabaseService.cs
│  ├─ ExportService.cs
│  └─ SettingsService.cs
├─ Data/
│  ├─ DbContext.cs
│  ├─ Migrations/
│  └─ Repositories/
├─ Helpers/
│  ├─ TimeFormatter.cs
│  ├─ WindowTrackingHelper.cs
│  └─ NotificationHelper.cs
├─ Assets/
│  ├─ Icons/
│  └─ Styles/
└─ README.md
```

---

## 15. MVP Scope

Build the first version with these features only:

- project dropdown
- task type dropdown
- start/pause/stop timer
- central live timer
- current active app + window title
- local SQLite database
- idle auto-pause after 10 minutes
- daily usage table
- Excel export
- settings for idle timeout and project/task management

Do not delay MVP for advanced analytics or cloud sync.

---

## 16. Future Enhancements

Optional later features:

- charts and graphs
- weekly productivity trends
- manual time entry editing
- tags or labels
- screenshots during sessions
- tray mode and background tracking
- startup with Windows
- password lock for reports
- browser extension for more accurate URL tracking
- CSV export in addition to Excel
- PDF report export

---

## 17. Acceptance Criteria

Branding acceptance checks:

- main product name must be **Rajon Tracker**
- window title should display **Rajon Tracker - Workflow & Time Tracker Dashboard**
- generated installer and output application should use the name **Rajon Tracker**


The build is acceptable when all of the following are true:

1. App runs locally on Windows as an `.exe`
2. User can create and select projects
3. User can create and select task types
4. Timer starts, pauses, resumes, and stops correctly
5. Current app and current window title are shown while timer is active
6. Activity data is saved into a local SQLite database
7. App auto-pauses after 10 minutes of inactivity
8. Daily usage breakdown is visible in dashboard table
9. Excel export generates a valid `.xlsx` file
10. App works without internet connection

---

## 18. Direct Build Prompt for Codex / Cursor / Antigravity / VS Code AI

Copy the prompt below into your coding assistant.

```text
Build a Windows desktop application named "Rajon Tracker" using C# WPF and SQLite. Use "Rajon Tracker - Workflow & Time Tracker Dashboard" as the main window title.

Requirements:
- Create a single-window dashboard UI inspired by a modern Windows time tracker.
- Top section must contain:
  - Project dropdown with Add New Project option
  - Task Type dropdown
  - Large center timer in HH:MM:SS format
  - Status indicator: Active, Paused, Idle/Auto-paused
  - Start, Pause, Stop & Save buttons
- Middle section must contain:
  - Current Focus panel showing active application, active window/document title, and website/domain when available
  - Today's Usage Breakdown table with columns: App/Website Name, Time Spent, % of Total
- Bottom section must contain:
  - Settings & Preferences button
  - Download Excel Report (.xlsx) button

Functional behavior:
- User selects a project and task type before starting a timer
- Only one timer can run at a time
- Timer must save sessions to local SQLite database
- Track active foreground application and window title while timer is running
- Try to detect website/domain for browser windows when possible; otherwise save browser name + page title
- If no mouse movement for 10 minutes, auto-pause the timer
- On user return, show prompt to resume or keep paused
- Store all data locally only
- Export reporting data to .xlsx

Database tables:
- projects
- task_types
- sessions
- activity_logs
- settings

Technical expectations:
- Use MVVM pattern
- Use SQLite for local storage
- Use Windows APIs for foreground window and idle detection
- Use ClosedXML or OpenXML for Excel export
- Create clean, modular services for timer, activity tracking, idle detection, database, and export
- Make UI polished with rounded cards, modern spacing, and readable typography

Please generate:
1. project structure
2. models
3. services
4. SQLite schema initialization
5. WPF XAML for dashboard UI
6. main view model
7. timer logic
8. idle detection logic
9. activity tracking logic
10. Excel export logic
11. settings window/dialog
12. instructions to build into an .exe
```

---

## 19. Final Recommendation

For your exact use case, the best implementation is:

- **C# + WPF + SQLite + Windows API + Excel export library**

This will give you:

- native Windows performance
- local offline use
- clean `.exe` deployment
- reliable timer and activity tracking
- easy future expansion

---

## 20. Delivery Note

Use this document as:

- a product requirements document
- a UI specification
- a technical implementation guide
- a direct AI coding prompt source


