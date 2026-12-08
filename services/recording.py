"""Local exam clips, gated by per-session consent and a persistent UI indicator."""
import datetime
import logging
from pathlib import Path
import re
import shutil
import time
import uuid

from PySide6.QtCore import QObject, QProcess, QTimer, Qt, Signal
from PySide6.QtGui import QImage

from services.video_encoder import FPS, ffmpeg_executable, frame_dimensions, raw_video_args, validate_mp4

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
    """Grab only the consented QScreen; encode RGB frames in a child process.

    FFmpeg receives pixels over stdin, not a desktop-capture source. Closing
    the pipe stops recording and flushes the MP4; if this app dies, the child
    cannot acquire any more screen pixels. No Qt Multimedia recorder lives
    in the UI process.
    """
    finished = Signal(str, float, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = None
        self.output = None
        self.screen = None
        self.error = ""
        self.stopping = False
        self.frames = 0
        self.width = self.height = 0
        self.last_progress = 0
        self.diagnostics = ""
        self.capture_timer = QTimer(self)
        self.capture_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.capture_timer.setInterval(1000 // FPS)
        self.capture_timer.timeout.connect(self._capture_frame)
        self.watchdog = QTimer(self)
        self.watchdog.setSingleShot(True)
        self.watchdog.timeout.connect(self._timeout)

    def start(self, screen, path):
        if self.output is not None:
            raise RuntimeError("Previous clip is still finalizing")
        executable = ffmpeg_executable()
        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            raise RuntimeError("The selected screen cannot be captured")
        self.width, self.height = frame_dimensions(pixmap.width(), pixmap.height())
        self.screen = screen
        self.output = Path(path)
        self.error = ""
        self.diagnostics = ""
        self.stopping = False
        self.frames = 0
        self.last_progress = time.monotonic()
        process = QProcess(self)
        self.process = process
        process.started.connect(self._started)
        process.finished.connect(self._process_finished)
        process.errorOccurred.connect(self._process_error)
        process.readyReadStandardError.connect(self._read_diagnostics)
        self.watchdog.start(15_000)
        process.start(executable, raw_video_args(self.width, self.height, self.output))

    def _started(self):
        self.watchdog.stop()
        if self.stopping:
            self.process.closeWriteChannel()
            self.watchdog.start(15_000)
            return
        self.last_progress = time.monotonic()
        self.capture_timer.start()
        self._capture_frame()

    def _capture_frame(self):
        if self.process is None or self.stopping:
            return
        if self.process.bytesToWrite() > 0:
            # Never enqueue an unbounded number of large frames when the
            # machine is overloaded. A persistent stall fails the clip.
            if time.monotonic() - self.last_progress > 5:
                self._abort("The video encoder stopped accepting frames")
            return
        try:
            pixmap = self.screen.grabWindow(0)
            if pixmap.isNull():
                raise RuntimeError("The selected screen is unavailable")
            image = pixmap.toImage().scaled(self.width, self.height).convertToFormat(QImage.Format.Format_RGB888)
            if image.isNull() or image.bytesPerLine() != self.width * 3:
                raise RuntimeError("Invalid screen image")
            frame = bytes(image.constBits())
            if len(frame) != self.width * self.height * 3:
                raise RuntimeError("Incomplete screen image")
            if self.process.write(frame) != len(frame):
                raise RuntimeError("The video encoder rejected a frame")
            self.frames += 1
            self.last_progress = time.monotonic()
            if self.frames >= 120 * FPS:
                self.stop()
        except Exception as exc:
            self._abort(str(exc))

    def stop(self):
        if self.output is None or self.stopping:
            return
        self.stopping = True
        self.capture_timer.stop()
        self.watchdog.start(15_000)
        if self.process.state() == QProcess.ProcessState.Running:
            self.process.closeWriteChannel()
        elif self.process.state() == QProcess.ProcessState.NotRunning:
            self._complete("Video encoder stopped unexpectedly")

    def _read_diagnostics(self):
        if self.process is not None:
            message = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
            self.diagnostics = (self.diagnostics + message)[-1500:]

    def _process_error(self, error):
        if self.process is None:
            return
        if error == QProcess.ProcessError.FailedToStart:
            self._complete("Could not start the bundled video encoder: " + self.process.errorString())
        elif error in (QProcess.ProcessError.WriteError, QProcess.ProcessError.ReadError):
            self._abort("Video encoder communication failed: " + self.process.errorString())
        # A crashed process emits finished; handle it there exactly once.

    def _timeout(self):
        self._abort("Video encoder timed out while starting or saving the clip")

    def _abort(self, message):
        if self.output is None:
            return
        self.error = message
        self.stopping = True
        self.capture_timer.stop()
        self.watchdog.stop()
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self._complete(message)
        else:
            self.process.kill()

    def _process_finished(self, exit_code, exit_status):
        if self.output is None:
            return
        self._read_diagnostics()
        error = self.error
        if not error and (exit_code != 0 or exit_status != QProcess.ExitStatus.NormalExit):
            error = self.diagnostics.strip() or f"Video encoder failed (exit {exit_code})"
        if not error and not self.stopping:
            error = "Video encoder exited before the recording was stopped"
        if not error:
            try:
                if self.frames <= 0:
                    raise ValueError("No screen frames were captured")
                validate_mp4(self.output)
            except (OSError, ValueError) as exc:
                error = str(exc)
        self._complete(error)

    def _complete(self, error):
        if self.output is None:
            return
        self.capture_timer.stop()
        self.watchdog.stop()
        output, self.output = self.output, None
        process, self.process = self.process, None
        self.screen = None
        duration = self.frames / FPS
        if process is not None:
            process.deleteLater()
        if error:
            logging.getLogger(__name__).warning("Clip encoding failed: %s", error)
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
        self.screen_name = ""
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
        self.screen_name = screen.name()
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
                self.session_id, rule, title, process_name, self.screen_name, self.consent_at, self.final_path)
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
            self.status_changed.emit("Saving video clip")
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
        total = 0
        for path in clips_directory().glob("*.mp4"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except FileNotFoundError:
                continue
        return total

    def _finished(self, path, duration, error):
        if self.event_id is None:
            return
        try:
            if error:
                raise RuntimeError(error)
            if Path(path) != self.pending_path or duration <= 0:
                raise ValueError("The recorder returned an invalid clip")
            Path(path).replace(self.final_path)
            database.update_recording_event(self.event_id, "Ready", duration)
        except Exception as exc:
            self._failed(str(exc))
            return
        self.event_id = None
        self.pending_path = self.final_path = None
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
        if self.pending_path is not None:
            try:
                self.pending_path.unlink(missing_ok=True)
            except OSError:
                logging.getLogger(__name__).warning("Could not remove incomplete clip")
        self.pending_path = self.final_path = None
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
            managed_clip(event["clip_path"]).with_suffix(".repair.partial.mp4").unlink(missing_ok=True)
            database.update_recording_event(event["id"], "Expired", event["duration_seconds"], "Clip removed by retention policy")

    def _notice(self, reason):
        event_id = database.create_recording_event(
            self.session_id, reason, "", "", self.screen_name, self.consent_at, "")
        database.update_recording_event(event_id, "Notice")
        self.events_changed.emit()
