"""Session timing uses a monotonic clock and five-second SQLite checkpoints."""
import datetime
import time

from PySide6.QtCore import QObject, QTimer, Signal

import database
from database import get_setting
from services.idle_monitor import get_idle_duration_seconds
from services.window_monitor import get_active_window_info


class TrackerService(QObject):
    time_updated = Signal(str)
    status_updated = Signal(str)
    focus_updated = Signal(str, str, str)
    foreground_observed = Signal(str, str, str, str)
    idle_threshold_reached = Signal(int)

    def __init__(self):
        super().__init__()
        self.is_running = False
        self.is_paused = False
        self.session_id = None
        self.project_id = None
        self.start_timestamp = 0
        self.current_session_seconds = 0
        self.historical_project_seconds = 0
        self.idle_seconds_accumulated = 0
        self.current_log_id = None
        self.current_window_key = None
        self.log_start_timestamp = 0
        self.last_checkpoint = 0
        self.tick_timer = QTimer(self)
        self.tick_timer.timeout.connect(self._tick)

    def start_session(self, project_id, custom_start_dt=None):
        if self.is_running:
            return False
        start = custom_start_dt or datetime.datetime.now()
        session_id = database.create_session(project_id, start.isoformat())
        self.project_id = project_id
        self.session_id = session_id
        self.historical_project_seconds = database.get_project_total_time(project_id)
        self.current_session_seconds = max(0, (datetime.datetime.now() - start).total_seconds()) if custom_start_dt else 0
        self.start_timestamp = time.monotonic()
        self.last_checkpoint = self.start_timestamp
        self.idle_seconds_accumulated = 0
        self.is_running = True
        self.is_paused = False
        self.tick_timer.start(1000)
        self.status_updated.emit("Active")
        self._observe_foreground()
        return True

    def current_elapsed_seconds(self):
        seconds = self.current_session_seconds
        if self.is_running and not self.is_paused:
            seconds += max(0, time.monotonic() - self.start_timestamp)
        return int(seconds)

    def project_total_seconds(self, project_id):
        if self.is_running and self.project_id == project_id:
            return self.historical_project_seconds + self.current_elapsed_seconds()
        return database.get_project_total_time(project_id)

    def checkpoint(self):
        if not self.is_running:
            return 0
        seconds = self.current_elapsed_seconds()
        if not self.is_paused:
            database.update_session_status(self.session_id, "Active", seconds, self.idle_seconds_accumulated)
            if self.current_log_id:
                database.checkpoint_activity(self.current_log_id, int(max(0, time.monotonic() - self.log_start_timestamp)))
        self.last_checkpoint = time.monotonic()
        return seconds

    def pause_session(self):
        if not self.is_running or self.is_paused:
            return
        self.current_session_seconds = self.current_elapsed_seconds()
        database.update_session_status(self.session_id, "Paused", self.current_session_seconds, self.idle_seconds_accumulated)
        self.is_paused = True
        self._close_current_activity()
        self.status_updated.emit("Paused")

    def resume_session(self):
        if not self.is_running or not self.is_paused:
            return
        database.update_session_status(self.session_id, "Active", self.current_session_seconds, self.idle_seconds_accumulated)
        self.start_timestamp = time.monotonic()
        self.is_paused = False
        self.status_updated.emit("Active")
        self._observe_foreground()

    def stop_session(self, note="", finish_exam=False):
        if not self.is_running:
            return False
        seconds = self.current_elapsed_seconds()
        self._close_current_activity()
        database.finish_session(self.session_id, seconds, self.idle_seconds_accumulated, note, finish_exam)
        self.current_session_seconds = seconds
        self.tick_timer.stop()
        self.is_running = False
        self.is_paused = False
        self.session_id = None
        self.time_updated.emit("00:00:00")
        self.status_updated.emit("Stopped")
        return True

    def _tick(self):
        if not self.is_running or self.is_paused:
            return
        now = time.monotonic()
        try:
            idle_minutes = max(1, min(120, int(get_setting("idle_timeout_minutes", "10"))))
        except (TypeError, ValueError):
            idle_minutes = 10
        idle = min(max(0, get_idle_duration_seconds()), max(0, now - self.start_timestamp))
        if idle >= idle_minutes * 60:
            self.current_session_seconds += max(0, now - self.start_timestamp - idle)
            self.idle_seconds_accumulated += int(idle)
            database.update_session_status(self.session_id, "Idle", int(self.current_session_seconds), self.idle_seconds_accumulated)
            self.is_paused = True
            self._close_current_activity()
            cutoff = (datetime.datetime.now() - datetime.timedelta(seconds=idle)).isoformat()
            database.trim_idle_activity(self.session_id, cutoff)
            self.status_updated.emit("Idle / Auto-paused")
            self.idle_threshold_reached.emit(idle_minutes)
        else:
            self._observe_foreground()
            if now - self.last_checkpoint >= 5:
                self.checkpoint()
        hours, rest = divmod(self.current_elapsed_seconds(), 3600)
        minutes, seconds = divmod(rest, 60)
        self.time_updated.emit(f"{hours:02d}:{minutes:02d}:{seconds:02d}")

    def refresh_privacy_settings(self):
        if get_setting("record_activity", "1") != "1":
            self._close_current_activity()
            self.focus_updated.emit("", "", "")

    def _observe_foreground(self):
        if get_setting("record_activity", "1") != "1":
            self.refresh_privacy_settings()
            return
        info = get_active_window_info()
        app_name, process_name, title, website = info
        self.foreground_observed.emit(*(value or "" for value in info))
        key = (process_name, title)
        if key == self.current_window_key:
            return
        self._close_current_activity()
        self.current_window_key = key
        self.focus_updated.emit(app_name or "", title or "", website or "")
        if process_name:
            self.log_start_timestamp = time.monotonic()
            self.current_log_id = database.add_activity_log(
                self.session_id, app_name, process_name, title, website, datetime.datetime.now().isoformat())

    def _close_current_activity(self):
        if self.current_log_id:
            database.update_activity_log_end(
                self.current_log_id, datetime.datetime.now().isoformat(),
                int(max(0, time.monotonic() - self.log_start_timestamp)))
        self.current_log_id = None
        self.current_window_key = None

    def get_project_usage(self, project_id):
        return database.get_project_usage(project_id)
