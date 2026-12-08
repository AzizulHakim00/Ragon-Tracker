"""Profile, project, and preference dialogs for the local desktop app."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QPlainTextEdit, QScrollArea,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)

import database
from services.recording import bounded_setting, keywords_from_text


def _label(text, style="MutedText"):
    label = QLabel(text)
    label.setProperty("class", style)
    label.setWordWrap(True)
    return label


class OnboardingDialog(QDialog):
    """Only persist profile choices after a valid, consented acceptance."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Welcome to Rajon Tracker")
        self.setMinimumWidth(510)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 30, 32, 28)
        layout.setSpacing(16)
        layout.addWidget(_label("Make this workspace yours", "DialogTitle"))
        layout.addWidget(_label("Track project time on this computer, even without internet. Your reports and activity history stay in local storage."))
        card = QFrame()
        card.setProperty("class", "Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setVerticalSpacing(16)
        self.university_input = QLineEdit()
        self.university_input.setPlaceholderText("University or institution")
        self.university_input.setAccessibleName("University or institution")
        self.university_input.setMaxLength(160)
        form.addRow("Institution *", self.university_input)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Optional")
        self.name_input.setAccessibleName("Your name")
        self.name_input.setMaxLength(120)
        form.addRow("Your name", self.name_input)
        layout.addWidget(card)
        layout.addWidget(_label("During a timer, Rajon Tracker can record the foreground app and window title for activity reports. Idle time pauses automatically. Nothing is uploaded."))
        self.activity_checkbox = QCheckBox("Record foreground activity during sessions")
        self.activity_checkbox.setChecked(True)
        layout.addWidget(self.activity_checkbox)
        self.consent_checkbox = QCheckBox("I understand that this information is stored locally")
        layout.addWidget(self.consent_checkbox)
        self.error_label = _label("", "ErrorText")
        layout.addWidget(self.error_label)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        proceed = QPushButton("Continue")
        proceed.setProperty("class", "PrimaryBtn")
        proceed.setDefault(True)
        proceed.clicked.connect(self.accept)
        buttons.addWidget(proceed)
        layout.addLayout(buttons)

    def accept(self):
        university = self.university_input.text().strip()
        if not university:
            self.error_label.setText("Enter an institution name. Independent users can enter “Independent”.")
            self.university_input.setFocus()
            return
        if not self.consent_checkbox.isChecked():
            self.error_label.setText("Acknowledge how your information is stored before continuing.")
            self.consent_checkbox.setFocus()
            return
        try:
            database.save_settings({
                "university_name": university,
                "display_name": self.name_input.text().strip(),
                "record_activity": "1" if self.activity_checkbox.isChecked() else "0",
                "onboarding_complete": "1",
            })
        except Exception as exc:
            self.error_label.setText(f"Could not save your profile: {exc}")
            return
        super().accept()


class ManageProjectsDialog(QDialog):
    def __init__(self, parent=None, active_project_id=None):
        super().__init__(parent)
        self.active_project_id = active_project_id
        self.projects = []
        self.setWindowTitle("Projects")
        self.setMinimumSize(510, 500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 24)
        layout.setSpacing(15)
        layout.addWidget(_label("Manage projects", "DialogTitle"))
        layout.addWidget(_label("Create a reusable project or a one-time exam. Archived projects remain in your reports and history."))
        self.project_list = QListWidget()
        self.project_list.setAccessibleName("Projects")
        layout.addWidget(self.project_list, 1)
        row = QHBoxLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Project name")
        self.name_input.setAccessibleName("New project name")
        self.name_input.returnPressed.connect(self.add_project)
        row.addWidget(self.name_input, 3)
        self.mode_input = QComboBox()
        self.mode_input.addItem("Normal", "normal")
        self.mode_input.addItem("Exam", "exam")
        self.mode_input.setAccessibleName("Project mode")
        row.addWidget(self.mode_input, 1)
        layout.addLayout(row)
        buttons = QHBoxLayout()
        add = QPushButton("Add project")
        add.setProperty("class", "PrimaryBtn")
        add.clicked.connect(self.add_project)
        buttons.addWidget(add)
        archive = QPushButton("Archive selected")
        archive.clicked.connect(self.delete_project)
        buttons.addWidget(archive)
        buttons.addStretch()
        close = QPushButton("Done")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.load_data()

    def load_data(self):
        selected_id = self.project_list.currentItem().data(Qt.UserRole) if self.project_list.currentItem() else None
        self.projects = database.get_projects(active_only=False)
        self.project_list.clear()
        for project in self.projects:
            mode = "Exam" if project.get("mode") == "exam" else "Normal"
            state = "Finished" if project.get("exam_completed") else ("Archived" if not project.get("is_active") else "Active")
            item = QListWidgetItem(f"{project['name']}    ·    {mode}    ·    {state}")
            item.setData(Qt.UserRole, project["id"])
            self.project_list.addItem(item)
            if project["id"] == selected_id:
                self.project_list.setCurrentItem(item)

    def add_project(self):
        name = self.name_input.text().strip()
        if not name:
            self.name_input.setFocus()
            return
        try:
            added = database.add_project(name, mode=self.mode_input.currentData())
        except Exception as exc:
            QMessageBox.warning(self, "Project not added", str(exc))
            return
        if not added:
            QMessageBox.warning(self, "Project not added", "A project with this name already exists.")
            return
        self.name_input.clear()
        self.mode_input.setCurrentIndex(0)
        self.load_data()

    def delete_project(self):
        item = self.project_list.currentItem()
        if item is None:
            return
        project_id = item.data(Qt.UserRole)
        project = next((p for p in self.projects if p["id"] == project_id), None)
        if project is None or not project.get("is_active"):
            return
        if project_id == self.active_project_id:
            QMessageBox.warning(self, "Project in use", "Stop the current session before archiving this project.")
            return
        if QMessageBox.question(self, "Archive project", f"Archive “{project['name']}”? Its time and activity history will remain available.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            database.delete_project(project_id)
        except Exception as exc:
            QMessageBox.warning(self, "Could not archive project", str(exc))
            return
        self.load_data()


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(620, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 24)
        layout.setSpacing(15)
        layout.addWidget(_label("Settings", "DialogTitle"))
        layout.addWidget(_label("Your preferences and data are stored on this computer."))
        card = QFrame()
        card.setProperty("class", "Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setVerticalSpacing(16)
        self.university_input = QLineEdit(database.get_setting("university_name", ""))
        self.university_input.setMaxLength(160)
        self.university_input.setAccessibleName("University or institution")
        form.addRow("Institution *", self.university_input)
        self.name_input = QLineEdit(database.get_setting("display_name", ""))
        self.name_input.setMaxLength(120)
        self.name_input.setAccessibleName("Your name")
        form.addRow("Your name", self.name_input)
        self.idle_input = QSpinBox()
        self.idle_input.setRange(1, 120)
        try:
            self.idle_input.setValue(int(database.get_setting("idle_timeout_minutes", "10")))
        except (TypeError, ValueError):
            self.idle_input.setValue(10)
        self.idle_input.setSuffix(" min")
        self.idle_input.setAccessibleName("Idle pause after minutes")
        form.addRow("Pause after idle", self.idle_input)
        export_row = QHBoxLayout()
        self.export_folder_input = QLineEdit(database.get_setting("export_folder", str(Path.home())))
        self.export_folder_input.setAccessibleName("Default export folder")
        export_row.addWidget(self.export_folder_input)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self.browse_export_folder)
        export_row.addWidget(browse)
        form.addRow("Export folder", export_row)
        self.activity_checkbox = QCheckBox("Record foreground app and window title while tracking")
        self.activity_checkbox.setChecked(database.get_setting("record_activity", "1") == "1")
        form.addRow("Activity", self.activity_checkbox)
        self.exam_recording_checkbox = QCheckBox("Offer automatic exam clips with student consent")
        self.exam_recording_checkbox.setChecked(database.get_setting("exam_recording_enabled", "0") == "1")
        form.addRow("Exam video", self.exam_recording_checkbox)
        self.keywords_input = QPlainTextEdit(database.get_setting("recording_keywords", ""))
        self.keywords_input.setMaximumHeight(75)
        self.keywords_input.setAccessibleName("Recording trigger keywords, comma separated")
        form.addRow("Trigger keywords", self.keywords_input)
        self.clip_input = QSpinBox()
        self.clip_input.setRange(5, 120)
        self.clip_input.setValue(bounded_setting("recording_clip_seconds", 30, 5, 120))
        self.clip_input.setSuffix(" s after last match")
        form.addRow("Clip duration", self.clip_input)
        self.storage_input = QSpinBox()
        self.storage_input.setRange(32, 10240)
        self.storage_input.setValue(bounded_setting("recording_storage_mb", 512, 32, 10240))
        self.storage_input.setSuffix(" MB")
        form.addRow("Video storage limit", self.storage_input)
        self.retention_input = QSpinBox()
        self.retention_input.setRange(1, 365)
        self.retention_input.setValue(bounded_setting("recording_retention_days", 7, 1, 365))
        self.retention_input.setSuffix(" days")
        form.addRow("Keep clips for", self.retention_input)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(card)
        layout.addWidget(scroll, 1)
        layout.addWidget(_label("Turning off activity recording does not erase existing history. Session time will still be saved."))
        self.error_label = _label("", "ErrorText")
        layout.addWidget(self.error_label)
        layout.addStretch()
        buttons = QHBoxLayout()
        backup = QPushButton("Back up data…")
        backup.clicked.connect(self.backup_data)
        buttons.addWidget(backup)
        buttons.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        save = QPushButton("Save settings")
        save.setProperty("class", "PrimaryBtn")
        save.setDefault(True)
        save.clicked.connect(self.accept)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def browse_export_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose export folder", self.export_folder_input.text())
        if folder:
            self.export_folder_input.setText(folder)

    def backup_data(self):
        path, _ = QFileDialog.getSaveFileName(self, "Back up Rajon Tracker data", str(Path.home() / "Rajon_Tracker_backup.db"), "SQLite database (*.db)")
        if not path:
            return
        try:
            database.backup_database(path)
        except Exception as exc:
            QMessageBox.warning(self, "Backup failed", str(exc))
        else:
            QMessageBox.information(self, "Backup saved", f"Database backup saved to:\n{path}")

    def accept(self):
        university = self.university_input.text().strip()
        if not university:
            self.error_label.setText("Enter an institution name.")
            self.university_input.setFocus()
            return
        folder = self.export_folder_input.text().strip()
        if not folder or not Path(folder).is_dir():
            self.error_label.setText("Choose an existing export folder.")
            self.export_folder_input.setFocus()
            return
        if self.exam_recording_checkbox.isChecked() and (
                not self.activity_checkbox.isChecked() or not keywords_from_text(self.keywords_input.toPlainText())):
            self.error_label.setText("Exam clips require activity recording and at least one trigger keyword.")
            return
        try:
            database.save_settings({
                "university_name": university,
                "display_name": self.name_input.text().strip(),
                "idle_timeout_minutes": str(self.idle_input.value()),
                "export_folder": folder,
                "record_activity": "1" if self.activity_checkbox.isChecked() else "0",
                "exam_recording_enabled": "1" if self.exam_recording_checkbox.isChecked() else "0",
                "recording_keywords": ", ".join(keywords_from_text(self.keywords_input.toPlainText())),
                "recording_clip_seconds": str(self.clip_input.value()),
                "recording_storage_mb": str(self.storage_input.value()),
                "recording_retention_days": str(self.retention_input.value()),
            })
        except Exception as exc:
            self.error_label.setText(f"Could not save settings: {exc}")
            return
        super().accept()
