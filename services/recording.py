"""Local exam clips, gated by per-session consent and a persistent UI indicator."""
import datetime
import os
from pathlib import Path
import re
import shutil
import time
import uuid

from PySide6.QtCore import QObject, QSize, QTimer, QUrl, Signal
# Qt loads its FFmpeg plugin dynamically. Keep the wheel's DLL directory available.
import PySide6
_qt_dll_directory = None
if os.name == "nt" and hasattr(os, "add_dll_directory"):
    _qt_dll_directory = os.add_dll_directory(str(Path(PySide6.__file__).parent))

from PySide6.QtMultimedia import QMediaCaptureSession, QMediaFormat, QMediaRecorder, QScreenCapture

import config
import database


def keywords_from_text(text):
    return tuple(dict.fromkeys(word.strip().casefold() for word in re.split(r"[,\n]", text) if word.strip()))


def matching_rule(keywords, process_name, title):
    browser_suffixes = {
        "chrome.exe": "Google Chrome", "msedge.exe": "Microsoft Edge",
        "firefox.exe": "Mozilla Firefox", "brave.exe": "Brave", "opera.exe": "Opera",
    }
    suffix = browser_suffixes.get(process_name.casefold())
    if suffix:
        title = title.removesuffix(" - " + suffix)
        if title == suffix:
            title = ""
    haystack = f"{process_name} {title}".casefold()
    return next((word for word in keywords if word in haystack), "")


def bounded_setting(key, default, minimum, maximum):
    try:
        return max(minimum, min(maximum, int(database.get_setting(key, str(default)))))
    except (TypeError, ValueError):
        return default


def clips_directory():
    return Path(config.APP_DATA_DIR) / "recordings"


def managed_clip(path):
    candidate = Path(path).resolve()
    if candidate.parent != clips_directory().resolve() or candidate.suffix != ".mp4":
        raise ValueError("The clip is outside this profile's recordings folder")
    return candidate


class ScreenRecorder(QObject):
    """Qt's native screen capture and asynchronous MP4 finalization."""
    finished = Signal(str, float, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.capture = QScreenCapture(self)
        self.session = QMediaCaptureSession(self)
        self.recorder = QMediaRecorder(self)
        self.session.setScreenCapture(self.capture)
        self.session.setRecorder(self.recorder)
        media_format = QMediaFormat()
        media_format.setFileFormat(QMediaFormat.FileFormat.MPEG4)
        media_format.setVideoCodec(QMediaFormat.VideoCodec.MPEG4)
        self.recorder.setMediaFormat(media_format)
        self.recorder.setVideoFrameRate(10)
        self.recorder.setVideoBitRate(800_000)
        self.capture.errorOccurred.connect(self._error)
        self.recorder.errorOccurred.connect(self._error)
        self.recorder.recorderStateChanged.connect(self._state_changed)
        self.watchdog = QTimer(self)
        self.watchdog.setSingleShot(True)
        self.watchdog.timeout.connect(self._timeout)
        self.output = None
        self.error = ""
        self.stopping = False

    def start(self, screen, path):
        if self.output is not None:
            raise RuntimeError("Previous clip is still finalizing")
        self.output = Path(path)
        self.error = ""
        self.stopping = False
        self.capture.setScreen(screen)
        size = screen.size()
        width = min(1280, size.width())
        height = max(2, int(size.height() * width / max(1, size.width())))
        self.recorder.setVideoResolution(QSize(width - width % 2, height - height % 2))
        self.recorder.setOutputLocation(QUrl.fromLocalFile(str(self.output)))
        self.watchdog.start(10_000)
        self.capture.start()
        if self.output is not None:
            self.recorder.record()

    def stop(self):
        if self.output is None or self.stopping:
            return
        self.stopping = True
        self.watchdog.start(10_000)
        self.recorder.stop()
        self.capture.stop()
        if self.recorder.recorderState() == QMediaRecorder.RecorderState.StoppedState:
            self._finish()

    def _error(self, error, message):
        if self.output is None:
            return
        self.error = message or str(error)
        self.stop()

    def _timeout(self):
        self.error = "Screen recording timed out. Check Windows screen access and graphics support."
        self.stop()
        self._finish()

    def _state_changed(self, state):
        if state == QMediaRecorder.RecorderState.RecordingState:
            self.watchdog.stop()
        elif state == QMediaRecorder.RecorderState.StoppedState and self.stopping:
            self._finish()

    def _finish(self):
        if self.output is None:
            return
        self.watchdog.stop()
        self.capture.stop()
        output, self.output = self.output, None
        duration = self.recorder.duration() / 1000
        error = self.error
        if not error and (duration <= 0 or not output.is_file() or output.stat().st_size == 0):
            error = "The recorder produced no playable video"
        self.finished.emit(str(output), duration, error)


class ExamRecordingService(QObject):
    status_changed = Signal(str)
    events_changed = Signal()

    def __init__(self, parent=None, backend=None):
        super().__init__(parent)
        self.backend = backend or ScreenRecorder(self)
        self.backend.finished.connect(self._finished)
        self.session_id = None
        self.screen = None
        self.event_id = None
        self.pending_path = None
        self.final_path = None
        self.deadline = 0
        self.started = 0
        self.finalizing = False
        self.consent_at = ""
        self.rules = ()
        self.tail_seconds = 30
        self.storage_bytes = 512 * 1024 * 1024
        self.suspended = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check_limits)
        self.timer.start(1000)

    @property
    def busy(self):
        return self.event_id is not None

    def arm(self, session_id, screen, consent_at):
        if self.busy:
            raise ValueError("Wait for the previous recording to finish")
        session = database.get_session(session_id)
        project = database.get_project_by_id(session["project_id"]) if session else None
        if not project or project["mode"] != "exam" or session["status"] != "Active":
            raise ValueError("Screen recording is available for exam sessions")
        if not consent_at or screen is None:
            raise ValueError("Screen selection and consent are required")
        if database.get_setting("record_activity", "1") != "1":
            raise ValueError("Enable activity recording before arming exam clips")
        if database.get_setting("exam_recording_enabled", "0") != "1":
            raise ValueError("Exam recording is disabled in Settings")
        self.rules = keywords_from_text(database.get_setting("recording_keywords", ""))
        if not self.rules:
            raise ValueError("Enter at least one trigger keyword")
        self.tail_seconds = bounded_setting("recording_clip_seconds", 30, 5, 120)
        self.storage_bytes = bounded_setting("recording_storage_mb", 512, 32, 10240) * 1024 * 1024
        self._expire_clips()
        clips_directory().mkdir(parents=True, exist_ok=True)
        self.session_id = session_id
        self.screen = screen
        self.consent_at = consent_at
        self.suspended = False
        self._notice("Monitoring armed")
        self.status_changed.emit("Exam monitoring armed")

    def observe(self, app_name, process_name, title, page):
        if self.session_id is None or self.suspended or self.finalizing:
            return
        if (database.get_setting("record_activity", "1") != "1"
                or database.get_setting("exam_recording_enabled", "0") != "1"):
            self.disarm("Monitoring stopped because activity recording is off")
            return
        rule = matching_rule(self.rules, process_name, title)
        if not rule:
            return
        now = time.monotonic()
        if self.busy:
            self.deadline = min(self.started + 120, now + self.tail_seconds)
            return
        try:
            if self._storage_used() >= self.storage_bytes or shutil.disk_usage(clips_directory()).free < 64 * 1024 * 1024:
                raise OSError("Recording storage limit reached or disk space is low")
            self.final_path = clips_directory() / f"session-{self.session_id}-{uuid.uuid4().hex}.mp4"
            self.pending_path = self.final_path.with_suffix(".partial.mp4")
            self.event_id = database.create_recording_event(
                self.session_id, rule, title, process_name, self.screen.name(), self.consent_at, self.final_path)
            self.started = now
            self.deadline = now + self.tail_seconds
            self.status_changed.emit("Recording screen")
            self.events_changed.emit()
            self.backend.start(self.screen, self.pending_path)
        except Exception as exc:
            self._failed(str(exc))

    def pause(self):
        self.suspended = True
        self._stop_clip()
        if self.session_id is not None:
            self.status_changed.emit("Exam monitoring paused")

    def resume(self):
        self.suspended = False
        if self.session_id is not None:
            self.status_changed.emit("Exam monitoring armed")

    def disarm(self, reason="Exam monitoring stopped"):
        if self.session_id is not None:
            self._notice(reason)
        self.session_id = None
        self._stop_clip()
        self.status_changed.emit(reason)

    def _stop_clip(self):
        if self.busy and not self.finalizing:
            self.finalizing = True
            database.update_recording_event(self.event_id, "Finalizing")
            self.backend.stop()

    def _check_limits(self):
        if not self.busy or self.finalizing:
            return
        if (database.get_setting("record_activity", "1") != "1"
                or database.get_setting("exam_recording_enabled", "0") != "1"):
            self.disarm("Monitoring stopped because activity recording is off")
        elif self._storage_used() >= self.storage_bytes:
            self.disarm("Recording storage limit reached")
        elif time.monotonic() >= self.deadline:
            self._stop_clip()

    def _storage_used(self):
        return sum(path.stat().st_size for path in clips_directory().glob("*.mp4") if path.is_file())

    def _finished(self, path, duration, error):
        if self.event_id is None:
            return
        try:
            if error:
                raise RuntimeError(error)
            Path(path).replace(self.final_path)
            database.update_recording_event(self.event_id, "Ready", duration)
        except Exception as exc:
            self._failed(str(exc))
            return
        self.event_id = None
        self.finalizing = False
        self.events_changed.emit()
        if self.session_id is not None:
            self.status_changed.emit("Exam monitoring paused" if self.suspended else "Exam monitoring armed")
        else:
            self.status_changed.emit("Exam monitoring stopped")

    def _failed(self, message):
        if self.session_id is not None:
            self._notice("Monitoring stopped after a recording error")
        self.session_id = None
        if self.event_id is not None:
            database.update_recording_event(self.event_id, "Failed", detail=message)
        self.event_id = None
        self.finalizing = False
        self.backend.stop()
        self.status_changed.emit(f"Recording error — {message}")
        self.events_changed.emit()

    def _expire_clips(self):
        cutoff = datetime.datetime.now() - datetime.timedelta(
            days=bounded_setting("recording_retention_days", 7, 1, 365))
        for event in database.get_recording_events():
            if not event["clip_path"]:
                continue
            if event["status"] in ("Recording", "Finalizing", "Expired", "Deleted"):
                continue
            if datetime.datetime.fromisoformat(event["occurred_at"]) >= cutoff:
                continue
            managed_clip(event["clip_path"]).unlink(missing_ok=True)
            managed_clip(event["clip_path"]).with_suffix(".partial.mp4").unlink(missing_ok=True)
            database.update_recording_event(event["id"], "Expired", event["duration_seconds"], "Clip removed by retention policy")

    def _notice(self, reason):
        event_id = database.create_recording_event(
            self.session_id, reason, "", "", self.screen.name(), self.consent_at, "")
        database.update_recording_event(event_id, "Notice")
        self.events_changed.emit()
