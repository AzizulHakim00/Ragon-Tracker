import os
import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QHeaderView,
    QWidget,
)

import database
from config import APP_NAME, APP_REPORT_PREFIX, APP_WINDOW_TITLE, DEVELOPED_BY_TEXT
from services.exporter import export_to_excel, export_to_pdf
from services.tracker import TrackerService
from ui.dialogs import ManageProjectsDialog, SettingsDialog


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_WINDOW_TITLE)
        self.resize(1280, 800)
        self.setMinimumSize(1100, 700)

        self.tracker = TrackerService()
        self.tracker.time_updated.connect(self.update_timer_display)
        self.tracker.status_updated.connect(self.update_status_display)
        self.tracker.focus_updated.connect(self.update_focus_display)
        self.tracker.idle_threshold_reached.connect(self.handle_idle_threshold)

        self.selected_project_id = None
        self.setup_ui()
        self.refresh_projects_table()

        self.ui_refresh_timer = QTimer(self)
        self.ui_refresh_timer.timeout.connect(self.refresh_usage_table)
        self.ui_refresh_timer.timeout.connect(self.refresh_projects_table_times)
        self.ui_refresh_timer.start(5000)

        self.refresh_usage_table()

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(20, 20, 20, 20)

        top_frame = QFrame()
        top_frame.setProperty("class", "TopControl")
        top_frame.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        top_frame.setMaximumHeight(242)

        top_layout = QHBoxLayout(top_frame)
        top_layout.setContentsMargins(14, 14, 14, 14)
        top_layout.setSpacing(14)
        top_layout.setAlignment(Qt.AlignTop)

        left_panel = QFrame()
        left_panel.setProperty("class", "TopCard")
        left_top = QVBoxLayout(left_panel)
        left_top.setContentsMargins(14, 14, 14, 14)
        left_top.setSpacing(8)
        left_top.setAlignment(Qt.AlignTop)

        workspace_title = QLabel("Project Workspace")
        workspace_title.setProperty("class", "SectionTitle")
        workspace_note = QLabel("Manage projects and prepare tracking.")
        workspace_note.setProperty("class", "MetaText")
        workspace_note.setWordWrap(True)

        manage_proj_btn = QPushButton("Manage Projects")
        manage_proj_btn.setProperty("class", "ActionBtn")
        manage_proj_btn.clicked.connect(self.open_manage_projects)

        left_top.addWidget(workspace_title)
        left_top.addWidget(workspace_note)
        left_top.addStretch()
        left_top.addWidget(manage_proj_btn)

        center_panel = QFrame()
        center_panel.setProperty("class", "HeroCard")
        center_top = QVBoxLayout(center_panel)
        center_top.setContentsMargins(16, 14, 16, 14)
        center_top.setSpacing(8)
        center_top.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        timer_title = QLabel("Live Session Timer")
        timer_title.setProperty("class", "SectionTitle")
        timer_title.setAlignment(Qt.AlignCenter)

        self.timer_label = QLabel("00:00:00")
        self.timer_label.setProperty("class", "TimerDigit")
        self.timer_label.setAlignment(Qt.AlignCenter)

        self.status_label = QLabel("<font color='#A9B3C8'>&#9679;</font> Ready")
        self.status_label.setProperty("class", "StatusBadge")
        self.status_label.setAlignment(Qt.AlignCenter)

        self.start_time_label = QLabel("Session Started: -")
        self.start_time_label.setProperty("class", "TimeMeta")
        self.start_time_label.setAlignment(Qt.AlignCenter)

        center_top.addWidget(timer_title)
        center_top.addWidget(self.timer_label)
        center_top.addWidget(self.status_label)
        center_top.addWidget(self.start_time_label)

        right_panel = QFrame()
        right_panel.setProperty("class", "TopCard")
        right_top = QVBoxLayout(right_panel)
        right_top.setContentsMargins(14, 14, 14, 14)
        right_top.setSpacing(8)
        right_top.setAlignment(Qt.AlignTop)

        status_header = QHBoxLayout()
        status_header.setContentsMargins(0, 0, 0, 0)
        status_header.setSpacing(8)

        status_title = QLabel("Current Status")
        status_title.setProperty("class", "SectionTitle")
        status_header.addWidget(status_title)
        status_header.addStretch()

        right_top.addLayout(status_header)

        name_row, self.project_name_lbl = self.create_info_row("Project Name: -")
        start_row, self.project_start_lbl = self.create_info_row("Project Starting time: -")
        current_start_row, self.project_cur_start_lbl = self.create_info_row("Project Current Starting time: -")
        total_row, self.project_total_time_lbl = self.create_info_row("Total time: -")

        right_top.addWidget(name_row)
        right_top.addWidget(start_row)
        right_top.addWidget(current_start_row)
        right_top.addWidget(total_row)

        top_layout.addWidget(left_panel, 1)
        top_layout.addWidget(center_panel, 2)
        top_layout.addWidget(right_panel, 1)
        main_layout.addWidget(top_frame)

        mid_layout = QHBoxLayout()
        mid_layout.setSpacing(16)

        projects_frame = QFrame()
        projects_frame.setProperty("class", "Card")
        projects_layout = QVBoxLayout(projects_frame)
        projects_layout.setContentsMargins(16, 16, 16, 16)
        projects_layout.setSpacing(12)

        projects_header = QLabel("Projects (Select to view breakdown)")
        projects_header.setProperty("class", "Header")
        projects_layout.addWidget(projects_header)

        self.projects_table = QTableWidget(0, 3)
        self.projects_table.setHorizontalHeaderLabels(["Name", "Total Time", "Action"])
        self.projects_table.setAlternatingRowColors(True)
        self.projects_table.setShowGrid(False)
        self.projects_table.verticalHeader().setVisible(False)
        self.projects_table.verticalHeader().setDefaultSectionSize(50)
        self.projects_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.projects_table.setFocusPolicy(Qt.NoFocus)
        self.projects_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.projects_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.projects_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.projects_table.setColumnWidth(2, 126)
        self.projects_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.projects_table.setSelectionMode(QTableWidget.SingleSelection)
        self.projects_table.itemSelectionChanged.connect(self.on_project_selected)
        projects_layout.addWidget(self.projects_table)

        table_frame = QFrame()
        table_frame.setProperty("class", "Card")
        table_layout = QVBoxLayout(table_frame)
        table_layout.setContentsMargins(16, 16, 16, 16)
        table_layout.setSpacing(12)

        self.table_header = QLabel("Project Usage Breakdown")
        self.table_header.setProperty("class", "Header")
        table_layout.addWidget(self.table_header)

        self.usage_table = QTableWidget(0, 3)
        self.usage_table.setHorizontalHeaderLabels(["App / Website Name", "Time Spent", "% of Total"])
        self.usage_table.setAlternatingRowColors(True)
        self.usage_table.setShowGrid(False)
        self.usage_table.verticalHeader().setVisible(False)
        self.usage_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.usage_table.setFocusPolicy(Qt.NoFocus)
        self.usage_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        table_layout.addWidget(self.usage_table)

        mid_layout.addWidget(projects_frame, 1)
        mid_layout.addWidget(table_frame, 1)
        main_layout.addLayout(mid_layout)

        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        settings_btn = QPushButton("Settings & Preferences")
        settings_btn.setProperty("class", "ActionBtn")
        settings_btn.clicked.connect(self.open_settings)

        export_btn = QPushButton("Download Excel Report (.xlsx)")
        export_btn.setProperty("class", "ActionBtn")
        export_btn.clicked.connect(self.export_report)

        export_pdf_btn = QPushButton("Download PDF Report (.pdf)")
        export_pdf_btn.setProperty("class", "ActionBtn")
        export_pdf_btn.clicked.connect(self.export_report_pdf)

        bottom_layout.addWidget(settings_btn)
        bottom_layout.addStretch()
        bottom_layout.addWidget(export_pdf_btn)
        bottom_layout.addWidget(export_btn)
        main_layout.addLayout(bottom_layout)

        footer_label = QLabel(DEVELOPED_BY_TEXT)
        footer_label.setProperty("class", "Watermark")
        footer_label.setAlignment(Qt.AlignCenter)
        footer_label.setWordWrap(True)
        main_layout.addWidget(footer_label)

    def create_info_row(self, text):
        row_frame = QFrame()
        row_frame.setProperty("class", "InfoRow")

        row_layout = QHBoxLayout(row_frame)
        row_layout.setContentsMargins(12, 7, 12, 7)
        row_layout.setSpacing(0)

        label = QLabel(text)
        label.setProperty("class", "InfoText")
        label.setWordWrap(True)
        row_layout.addWidget(label)
        return row_frame, label

    def create_action_cell(self, button):
        cell = QWidget()
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(button)
        return cell

    def format_time(self, secs):
        h, rem = divmod(secs, 3600)
        m, s = divmod(rem, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d}"

    def is_exam_project(self, project):
        return bool(project and project.get("mode") == "exam")

    def reset_project_status_panel(self):
        self.project_name_lbl.setText("Project Name: -")
        self.project_start_lbl.setText("Project Starting time: -")
        self.project_cur_start_lbl.setText("Project Current Starting time: -")
        self.project_total_time_lbl.setText("Total time: -")
        self.start_time_label.setText("Session Started: -")

    def refresh_projects_table(self):
        projects = database.get_projects(active_only=True)
        self.projects_table.setRowCount(len(projects))

        for row, p in enumerate(projects):
            pid = p["id"]
            name_item = QTableWidgetItem(p["name"])
            name_item.setData(Qt.UserRole, pid)
            if self.is_exam_project(p):
                mode_text = "Exam Mode"
                if p.get("exam_completed"):
                    mode_text = "Exam Mode | Finished"
                name_item.setToolTip(mode_text)
            self.projects_table.setItem(row, 0, name_item)

            action_btn = QPushButton()
            action_btn.setProperty("compact", True)
            action_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

            if self.is_exam_project(p) and p.get("exam_completed"):
                action_btn.setText("Finished")
                action_btn.setProperty("class", "PauseBtn")
                action_btn.setEnabled(False)
                action_btn.setToolTip("This exam is already finished and cannot be started again.")
            elif self.tracker.is_running and self.tracker.project_id == pid:
                is_paused = self.tracker.is_paused
                if self.is_exam_project(p) and not is_paused:
                    action_btn.setText("Finished")
                else:
                    action_btn.setText("Resume" if is_paused else "Stop")
                action_btn.setProperty("class", "PauseBtn" if is_paused else "StopBtn")
                action_btn.clicked.connect(lambda _, p_id=pid: self.toggle_project_state(p_id))
            else:
                action_btn.setText("Start")
                action_btn.setProperty("class", "StartBtn")
                action_btn.clicked.connect(lambda _, p_id=pid: self.toggle_project_state(p_id))
                if self.tracker.is_running:
                    action_btn.setEnabled(False)

            self.projects_table.setCellWidget(row, 2, self.create_action_cell(action_btn))

        self.refresh_projects_table_times()

    def refresh_projects_table_times(self):
        for row in range(self.projects_table.rowCount()):
            item = self.projects_table.item(row, 0)
            if not item:
                continue
            pid = item.data(Qt.UserRole)

            total_seconds = int(database.get_project_total_time(pid))

            if self.tracker.is_running and self.tracker.project_id == pid:
                total_seconds += self.tracker.current_session_seconds
                if not self.tracker.is_paused:
                    import time

                    total_seconds += int(time.time() - self.tracker.start_timestamp)

            time_item = QTableWidgetItem(self.format_time(total_seconds))
            self.projects_table.setItem(row, 1, time_item)

    def on_project_selected(self):
        selected_items = self.projects_table.selectedItems()
        if not selected_items:
            self.selected_project_id = None
        else:
            row = selected_items[0].row()
            item = self.projects_table.item(row, 0)
            self.selected_project_id = item.data(Qt.UserRole)
            self.table_header.setText(f"Usage Breakdown: {item.text()}")

        self.refresh_usage_table()

    def toggle_project_state(self, project_id):
        proj = database.get_project_by_id(project_id)
        if not proj:
            return

        if self.is_exam_project(proj) and proj.get("exam_completed"):
            QMessageBox.information(
                self,
                "Exam Completed",
                "This exam is already finished. You cannot start another session for it.",
            )
            return

        if self.tracker.is_running:
            if self.tracker.project_id == project_id:
                if self.tracker.is_paused:
                    self.tracker.resume_session()
                else:
                    if self.is_exam_project(proj):
                        self.finish_exam(project_id)
                    else:
                        self.stop_timer()
            else:
                QMessageBox.warning(self, "Warning", "Another project is already running!")
        else:
            if not self.tracker.start_session(project_id):
                return

            now = datetime.datetime.now()
            start_str = now.strftime("%Y-%m-%d %H:%M:%S")
            self.start_time_label.setText(f"Session Started: {start_str}")

            if proj:
                self.project_name_lbl.setText(f"Project Name: {proj['name']}")
                self.project_start_lbl.setText(
                    f"Project Starting time: {str(proj['created_at'])[:19].replace('T', ' ')}"
                )
                self.project_cur_start_lbl.setText(f"Project Current Starting time: {start_str}")
                self.project_total_time_lbl.setText("Total time: 00:00:00")

            for row in range(self.projects_table.rowCount()):
                item = self.projects_table.item(row, 0)
                if item and item.data(Qt.UserRole) == project_id:
                    self.projects_table.selectRow(row)
                    break

        self.refresh_projects_table()

    def stop_timer(self):
        note, ok = QInputDialog.getText(
            self,
            "Stop Session",
            "Add optional note for this session (leave blank to skip):",
        )
        if not ok:
            return

        self.tracker.stop_session(note.strip())
        self.reset_project_status_panel()

        self.refresh_projects_table()
        self.refresh_usage_table()

    def finish_exam(self, project_id):
        project = database.get_project_by_id(project_id)
        if not self.is_exam_project(project):
            return

        reply = QMessageBox.question(
            self,
            "Finish Exam",
            (
                f"You will not be able to start another session for the exam '{project['name']}'.\n\n"
                "Are you sure you want to finish this exam?"
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self.tracker.stop_session("Exam finished")
        database.mark_exam_project_completed(project_id)
        self.reset_project_status_panel()
        self.refresh_projects_table()
        self.refresh_usage_table()

    def update_timer_display(self, text):
        self.timer_label.setText(text)

        if self.tracker.is_running:
            total_seconds = int(database.get_project_total_time(self.tracker.project_id))
            total_seconds += self.tracker.current_session_seconds
            if not self.tracker.is_paused:
                import time

                total_seconds += int(time.time() - self.tracker.start_timestamp)

            self.project_total_time_lbl.setText(f"Total time: {self.format_time(total_seconds)}")

    def update_status_display(self, text):
        color = "#9E9E9E"
        if text == "Active":
            color = "#4CAF50"
        elif text == "Paused":
            color = "#FFC107"
        elif "Idle" in text:
            color = "#F44336"

        self.status_label.setText(f"<font color='{color}'>&#9679;</font> {text}")

        if "Idle" in text:
            self.refresh_projects_table()

    def update_focus_display(self, app_name, doc_title, web_site):
        pass

    def refresh_usage_table(self):
        if not self.selected_project_id:
            self.usage_table.setRowCount(0)
            return

        data = self.tracker.get_project_usage(self.selected_project_id)
        total_seconds = sum(item["total_seconds"] for item in data)

        self.usage_table.setRowCount(len(data))
        llm_keywords = [
            "chatgpt",
            "grok",
            "gemini",
            "claude",
            "deepseek",
            "copilot",
            "openai",
            "anthropic",
            "meta.ai",
        ]

        for row, item in enumerate(data):
            name = item["name"] or "Unknown"
            secs = item["total_seconds"]

            time_str = self.format_time(secs)
            pct = (secs / total_seconds * 100) if total_seconds > 0 else 0
            pct_str = f"{pct:.1f}%"

            name_item = QTableWidgetItem(name)
            time_item = QTableWidgetItem(time_str)
            pct_item = QTableWidgetItem(pct_str)

            if any(kw in name.lower() for kw in llm_keywords):
                name_item.setForeground(QColor("red"))
                time_item.setForeground(QColor("red"))
                pct_item.setForeground(QColor("red"))

            self.usage_table.setItem(row, 0, name_item)
            self.usage_table.setItem(row, 1, time_item)
            self.usage_table.setItem(row, 2, pct_item)

    def handle_idle_threshold(self, minutes):
        reply = QMessageBox.question(
            self,
            "Idle Detected",
            f"You were inactive for {minutes} minutes.\nResume timer or keep paused?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )

        if reply == QMessageBox.Yes and self.tracker.is_running:
            self.tracker.resume_session()

        self.refresh_projects_table()

    def open_manage_projects(self):
        d = ManageProjectsDialog(self)
        d.exec()
        self.refresh_projects_table()

    def open_settings(self):
        d = SettingsDialog(self)
        d.exec()

    def delete_project_direct(self, project_id):
        if self.tracker.is_running and self.tracker.project_id == project_id:
            QMessageBox.warning(self, "Warning", "Please stop the tracker before deleting this project.")
            return

        proj = database.get_project_by_id(project_id)
        if not proj:
            return

        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Are you sure you want to PERMANENTLY delete '{proj['name']}' and all its tracked time/data?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            database.delete_project(project_id)
            if self.selected_project_id == project_id:
                self.selected_project_id = None
                self.table_header.setText("Project Usage Breakdown")
                self.usage_table.setRowCount(0)
            self.refresh_projects_table()

    def export_report(self):
        target_project_id = None
        if self.tracker.is_running:
            target_project_id = self.tracker.project_id
        elif self.selected_project_id:
            target_project_id = self.selected_project_id

        if not target_project_id:
            QMessageBox.warning(
                self,
                "No Project Selected",
                "Please select a project from the table or start a timer first to generate its report.",
            )
            return

        proj_name = "Unknown"
        proj = database.get_project_by_id(target_project_id)
        if proj:
            proj_name = proj["name"]

        safe_name = "".join([c if c.isalnum() or c == " " else "_" for c in proj_name]).strip().replace(" ", "_")

        default_name = f"{APP_REPORT_PREFIX}_{safe_name}_{datetime.datetime.now().strftime('%Y%m%d')}.xlsx"
        default_path = os.path.join(os.path.expanduser("~"), "Desktop", default_name)

        filepath, _ = QFileDialog.getSaveFileName(self, "Save Excel Report", default_path, "Excel Files (*.xlsx)")
        if not filepath:
            return

        path = export_to_excel(target_project_id, filepath)
        if path:
            QMessageBox.information(self, "Export Successful", f"Excel Report saved to:\n{path}")
        else:
            QMessageBox.warning(self, "Export Failed", "Failed to generate Excel report.")

    def export_report_pdf(self):
        target_project_id = None
        if self.tracker.is_running:
            target_project_id = self.tracker.project_id
        elif self.selected_project_id:
            target_project_id = self.selected_project_id

        if not target_project_id:
            QMessageBox.warning(
                self,
                "No Project Selected",
                "Please select a project from the table or start a timer first to generate its PDF report.",
            )
            return

        proj_name = "Unknown"
        proj = database.get_project_by_id(target_project_id)
        if proj:
            proj_name = proj["name"]

        safe_name = "".join([c if c.isalnum() or c == " " else "_" for c in proj_name]).strip().replace(" ", "_")

        default_name = f"{APP_REPORT_PREFIX}_{safe_name}_{datetime.datetime.now().strftime('%Y%m%d')}.pdf"
        default_path = os.path.join(os.path.expanduser("~"), "Desktop", default_name)

        filepath, _ = QFileDialog.getSaveFileName(self, "Save PDF Report", default_path, "PDF Files (*.pdf)")
        if not filepath:
            return

        path = export_to_pdf(target_project_id, filepath)
        if path:
            QMessageBox.information(self, "Export Successful", f"PDF Report saved to:\n{path}")
        else:
            QMessageBox.warning(self, "Export Failed", "Failed to generate PDF report.")

    def closeEvent(self, event):
        if self.tracker.is_running:
            current_project = database.get_project_by_id(self.tracker.project_id)
            if self.is_exam_project(current_project):
                QMessageBox.warning(
                    self,
                    "Exam Session Active",
                    "Finish the exam before closing the application. Exam sessions cannot be stopped by quitting.",
                )
                event.ignore()
                return

        reply = QMessageBox.question(
            self,
            f"Quit {APP_NAME}",
            "Are you sure you want to fully close the application?\nAny currently running session will be stopped and saved permanently.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            if self.tracker.is_running:
                self.tracker.stop_session("Auto-saved on exit")
            event.accept()
        else:
            event.ignore()
