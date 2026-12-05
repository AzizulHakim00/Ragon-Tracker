import time
import datetime
from PySide6.QtCore import QObject, Signal, QTimer
import database
from services.window_monitor import get_active_window_info
from services.idle_monitor import get_idle_duration_seconds
from database import get_setting

class TrackerService(QObject):
    # Signals for UI updates
    time_updated = Signal(str)  # HH:MM:SS format
    status_updated = Signal(str) # "Active", "Paused", "Idle"
    focus_updated = Signal(str, str, str) # app_name, window_title, website
    
    # Signal when idle threshold reached (requires user choice)
    idle_threshold_reached = Signal(int) # amount of idle minutes

    def __init__(self):
        super().__init__()
        self.is_running = False
        self.is_paused = False
        self.session_id = None
        self.project_id = None
        self.task_type_id = None
        
        # Timing variables
        self.start_timestamp = 0
        self.current_session_seconds = 0
        self.historical_project_seconds = 0
        self.idle_seconds_accumulated = 0
        
        # Activity logging
        self.current_log_id = None
        self.current_window_title = None
        self.log_start_timestamp = 0
        
        # Qt timer for ticking every second
        self.tick_timer = QTimer(self)
        self.tick_timer.timeout.connect(self._tick)

    def start_session(self, project_id, custom_start_dt=None):
        if self.is_running:
            return False
            
        self.project_id = project_id
        
        start_time_iso = None
        if custom_start_dt:
            # We assume custom_start_dt is a python datetime object
            start_time_iso = custom_start_dt.isoformat()
            self.start_timestamp = custom_start_dt.timestamp()
        else:
            self.start_timestamp = time.time()
            start_time_iso = datetime.datetime.now().isoformat()
        
        # Create db record
        self.session_id = database.create_session(project_id, start_time_iso)
        
        self.is_running = True
        self.is_paused = False
        self.current_session_seconds = 0
        self.idle_seconds_accumulated = 0
        self.historical_project_seconds = database.get_project_total_time(project_id)
        
        # Start initial activity log
        self._record_new_activity()
        
        self.tick_timer.start(1000)
        self.status_updated.emit("Active")
        return True

    def pause_session(self):
        if not self.is_running or self.is_paused:
            return
            
        self.is_paused = True
        # Add current chunk to total
        self.current_session_seconds += int(time.time() - self.start_timestamp)
        database.update_session_status(self.session_id, "Paused", self.current_session_seconds)
        
        # Stop current activity log
        self._close_current_activity()
        
        self.status_updated.emit("Paused")

    def resume_session(self):
        if not self.is_running or not self.is_paused:
            return
            
        self.is_paused = False
        self.start_timestamp = time.time()
        database.update_session_status(self.session_id, "Active", self.current_session_seconds)
        
        # Start new activity log
        self._record_new_activity()
        
        self.status_updated.emit("Active")

    def stop_session(self, note=""):
        if not self.is_running:
            return False
            
        if not self.is_paused:
            # Calculate final chunk if we were active
            self.current_session_seconds += int(time.time() - self.start_timestamp)
            
        end_time_iso = datetime.datetime.now().isoformat()
        
        # Save to DB
        database.update_session_status(
            self.session_id, 
            status="Completed", 
            duration_seconds=self.current_session_seconds, 
            idle_seconds=self.idle_seconds_accumulated,
            end_time=end_time_iso
        )
        
        if note:
            # Simple direct update just for the note
            conn = database.get_connection()
            conn.execute("UPDATE sessions SET note=? WHERE id=?", (note, self.session_id))
            conn.commit()
            conn.close()
            
        self._close_current_activity()
        
        self.tick_timer.stop()
        self.is_running = False
        self.is_paused = False
        self.session_id = None
        self.time_updated.emit("00:00:00")
        self.status_updated.emit("Stopped")
        return True

    def _tick(self):
        if self.is_paused:
            return
            
        current_time = time.time()
        current_chunk_seconds = int(current_time - self.start_timestamp)
        display_seconds = self.historical_project_seconds + self.current_session_seconds + current_chunk_seconds
        
        # Format HH:MM:SS
        hours, remainder = divmod(display_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        self.time_updated.emit(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
        
        # Check idle
        idle_timeout_min = int(get_setting("idle_timeout_minutes", 10))
        idle_sec = get_idle_duration_seconds()
        
        if idle_sec > (idle_timeout_min * 60):
            # Auto pause
            self.is_paused = True
            # We don't want to count the idle time as active time, so we subtract the idle_sec from the chunk
            # Calculate actual active time before going idle
            actual_active_chunk = current_chunk_seconds - int(idle_sec)
            if actual_active_chunk < 0: actual_active_chunk = 0
            
            self.current_session_seconds += actual_active_chunk
            self.idle_seconds_accumulated += int(idle_sec)
            
            database.update_session_status(self.session_id, "Idle", self.current_session_seconds, self.idle_seconds_accumulated)
            self._close_current_activity()
            
            self.status_updated.emit("Idle / Auto-paused")
            self.idle_threshold_reached.emit(idle_timeout_min)
            return

        # Check Active Window changes
        app_name, process_name, window_title, website = get_active_window_info()
        
        if window_title != self.current_window_title:
            self.focus_updated.emit(app_name or "", window_title or "", website or "")
            self._close_current_activity()
            self._record_new_activity(app_name, process_name, window_title, website)

    def _record_new_activity(self, app_name=None, process_name=None, window_title=None, website=None):
        if not app_name:
            app_name, process_name, window_title, website = get_active_window_info()
            
        self.current_window_title = window_title
        self.log_start_timestamp = time.time()
        start_iso = datetime.datetime.now().isoformat()
        
        # Only log if we have valid data
        if process_name:
            self.current_log_id = database.add_activity_log(
                self.session_id, app_name, process_name, window_title, website, start_iso
            )

    def _close_current_activity(self):
        if self.current_log_id:
            end_timestamp = time.time()
            duration = int(end_timestamp - self.log_start_timestamp)
            end_iso = datetime.datetime.now().isoformat()
            database.update_activity_log_end(self.current_log_id, end_iso, duration)
            self.current_log_id = None
            self.current_window_title = None

    def get_project_usage(self, project_id):
        return database.get_project_usage(project_id)

