"""Visible recording consent, monitoring status, and local event review."""
import datetime
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView, QSizePolicy,
)

import database
from services.recording import bounded_setting, clips_directory, managed_clip
from services.video_encoder import conversion_args, ffmpeg_executable, validate_mp4


class RecordingConsentDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exam screen recording consent")
        self.setMinimumSize(620, 560)
        self.resize(640, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)
        text = QLabel(
            "During this exam, matching foreground titles or app names can start a video "
            "of the selected entire screen, including other windows and notifications. "
            "Clips stay on this Windows account. A floating indicator stays visible. "
            "You can stop monitoring using that indicator.")
        text.setWordWrap(True)
        text.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        layout.addWidget(text)
        rules = QLabel("Trigger keywords\n" + database.get_setting("recording_keywords", ""))
        rules.setWordWrap(True)
        rules.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        layout.addWidget(rules)
        limits = QLabel(
            f"Clips continue for {bounded_setting('recording_clip_seconds', 30, 5, 120)} seconds after a match, "
            "up to 120 seconds per clip. Continued matches can create another clip.\n"
            f"Storage budget {bounded_setting('recording_storage_mb', 512, 32, 10240)} MB. "
            f"Clips expire after {bounded_setting('recording_retention_days', 7, 1, 365)} days "
            "when monitoring next starts. Encoding may briefly exceed the storage budget.\n"
            "Flags request human review. Detection uses foreground titles and executable names.")
        limits.setWordWrap(True)
        limits.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        layout.addWidget(limits)
        self.screen_input = QComboBox()
        for screen in QGuiApplication.screens():
            self.screen_input.addItem(f"{screen.name()} ({screen.size().width()} × {screen.size().height()})", screen)
        layout.addWidget(self.screen_input)
        self.consent_checkbox = QCheckBox("I agree to recording this screen for this exam session")
        layout.addWidget(self.consent_checkbox)
        row = QHBoxLayout()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        self.start_button = QPushButton("Start exam with monitoring")
        self.start_button.setEnabled(False)
        self.start_button.clicked.connect(self.accept)
        self.consent_checkbox.toggled.connect(self.start_button.setEnabled)
        row.addWidget(cancel)
        row.addWidget(self.start_button)
        layout.addLayout(row)
        self.consent_at = ""

    def accept(self):
        if not self.consent_checkbox.isChecked() or self.screen_input.currentData() is None:
            return
        self.consent_at = datetime.datetime.now().isoformat()
        super().accept()


class RecordingIndicator(QWidget):
    stop_requested = Signal()

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.CustomizeWindowHint)
        self.setWindowTitle("Rajon Tracker exam monitoring")
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setStyleSheet("QWidget { background: #183b65; color: white; } QPushButton { padding: 6px; }")
        row = QHBoxLayout(self)
        self.label = QLabel("Exam monitoring armed")
        self.label.setWordWrap(True)
        row.addWidget(self.label, 1)
        stop = QPushButton("Stop monitoring")
        stop.clicked.connect(self.stop_requested)
        row.addWidget(stop)
        self.resize(480, 75)

    def closeEvent(self, event):
        self.stop_requested.emit()
        event.ignore()


class RecordingEventsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exam recording events")
        self.resize(1050, 600)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Local events across active and archived projects. Select an event to review its clip."))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Project", "When", "Rule", "Window title", "Status", "Seconds"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self.show_detail)
        layout.addWidget(self.table, 1)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.detail)
        self.repair = None
        self.repair_source = None
        self.repair_output = None
        self.repair_error = ""
        self.repair_timeout = QTimer(self)
        self.repair_timeout.setSingleShot(True)
        self.repair_timeout.timeout.connect(self._cancel_repair)
        row = QHBoxLayout()
        self.event_buttons = []
        for label, callback in (
            ("Refresh", self.refresh), ("Play clip", self.play_clip),
            ("Convert clip", self.convert_clip),
            ("Open recordings folder", self.open_folder), ("Delete selected clip", self.delete_clip),
            ("Close", self.accept),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
            self.event_buttons.append(button)
        self.cancel_conversion = QPushButton("Cancel conversion")
        self.cancel_conversion.clicked.connect(self._cancel_repair)
        self.cancel_conversion.hide()
        row.addWidget(self.cancel_conversion)
        layout.addLayout(row)
        self.events = []
        self.refresh()

    def refresh(self):
        self.events = database.get_recording_events()
        self.table.setRowCount(len(self.events))
        for row, event in enumerate(self.events):
            values = [event["project_name"], event["occurred_at"][:19].replace("T", " "),
                      event["rule"], event["window_title"], event["status"], f'{event["duration_seconds"]:.1f}']
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(str(value)))
        self.show_detail()

    def selected_event(self):
        row = self.table.currentRow()
        return self.events[row] if 0 <= row < len(self.events) else None

    def show_detail(self):
        event = self.selected_event()
        if event is None:
            self.detail.clear()
            return
        self.detail.setText(
            f'Session {event["session_id"]} · Screen {event["screen_name"]} · Consent {event["consent_at"]}\n'
            f'{event["clip_path"]}\n{event["detail"]}')

    def play_clip(self):
        event = self.selected_event()
        if not event or not event["clip_path"]:
            return
        try:
            path = managed_clip(event["clip_path"])
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Clip unavailable", str(exc))
            return
        if event["status"] != "Ready" or not path.is_file():
            QMessageBox.information(self, "Clip unavailable", "This clip is still saving, expired, missing, or failed.")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(self, "Could not open clip", "Choose an MP4 player in Windows, then try again.")

    def convert_clip(self):
        """Replace an older MP4 only after a successful, validated conversion."""
        if self.repair is not None:
            return
        event = self.selected_event()
        if not event or event["status"] != "Ready" or not event["clip_path"]:
            return
        try:
            path = managed_clip(event["clip_path"])
            if not path.is_file():
                raise ValueError("The selected clip is missing")
            try:
                validate_mp4(path)
            except ValueError:
                pass
            else:
                QMessageBox.information(self, "Already compatible", "This clip is already H.264 MP4. No conversion is needed.")
                return
            executable = ffmpeg_executable()
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Conversion unavailable", str(exc))
            return
        if QMessageBox.question(self, "Convert legacy clip",
                                "Convert this video to Windows-compatible H.264 MP4? "
                                "The original is replaced only after successful conversion. "
                                "Conversion is lossy; copy the original first if you need an exact archive.",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        output = path.with_suffix(".repair.partial.mp4")
        try:
            output.unlink(missing_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, "Conversion unavailable", str(exc))
            return
        self.repair_source, self.repair_output = path, output
        self.repair_error = ""
        process = QProcess(self)
        self.repair = process
        process.finished.connect(self._repair_finished)
        process.errorOccurred.connect(self._repair_process_error)
        self.table.setEnabled(False)
        for button in self.event_buttons:
            button.setEnabled(False)
        self.cancel_conversion.show()
        self.detail.setText("Converting locally. The original clip is unchanged until conversion succeeds.")
        self.repair_timeout.start(180_000)
        process.start(executable, conversion_args(path, output))

    def _cancel_repair(self):
        if self.repair is not None:
            self.repair_error = "Conversion cancelled or timed out"
            self.repair.kill()

    def _repair_process_error(self, error):
        if self.repair is not None and error == QProcess.ProcessError.FailedToStart:
            self.repair_error = self.repair.errorString()
            self._repair_finished(-1, QProcess.ExitStatus.CrashExit)

    def _repair_finished(self, exit_code, status):
        if self.repair is None:
            return
        self.repair_timeout.stop()
        process, self.repair = self.repair, None
        error = self.repair_error
        try:
            if error or exit_code != 0 or status != QProcess.ExitStatus.NormalExit:
                raise RuntimeError(error or bytes(process.readAllStandardError()).decode("utf-8", errors="replace")[-1000:]
                                   or "Video conversion failed")
            validate_mp4(self.repair_output)
            self.repair_output.replace(self.repair_source)
        except (OSError, ValueError, RuntimeError) as exc:
            error = str(exc)
        finally:
            try:
                self.repair_output.unlink(missing_ok=True)
            except OSError:
                pass
            process.deleteLater()
            self.repair_source = self.repair_output = None
            self.table.setEnabled(True)
            for button in self.event_buttons:
                button.setEnabled(True)
            self.cancel_conversion.hide()
            self.refresh()
        if error:
            QMessageBox.warning(self, "Conversion failed", "The original clip is unchanged.\n" + error)
        else:
            QMessageBox.information(self, "Conversion complete", "Select the clip and click Play clip.")

    def reject(self):
        if self.repair is not None:
            self._cancel_repair()
            return
        super().reject()

    def open_folder(self):
        clips_directory().mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(clips_directory())))

    def delete_clip(self):
        event = self.selected_event()
        if not event or not event["clip_path"] or event["status"] in ("Recording", "Finalizing"):
            return
        if QMessageBox.question(self, "Delete clip", "Delete this local video? The event metadata stays in the history.",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            path = managed_clip(event["clip_path"])
            path.unlink(missing_ok=True)
            path.with_suffix(".partial.mp4").unlink(missing_ok=True)
            path.with_suffix(".repair.partial.mp4").unlink(missing_ok=True)
            database.update_recording_event(event["id"], "Deleted", event["duration_seconds"])
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Could not delete clip", str(exc))
        self.refresh()
