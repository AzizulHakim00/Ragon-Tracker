import os
import tempfile
import unittest
import time
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtTest import QTest

import database
import config
from ui.dialogs import OnboardingDialog
from ui.main_window import MainWindow


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        patcher = mock.patch.object(database, "DB_PATH", os.path.join(self.folder.name, "ui.db"))
        patcher.start()
        self.addCleanup(patcher.stop)
        database.init_db()
        data_patch = mock.patch.object(config, "APP_DATA_DIR", self.folder.name)
        data_patch.start()
        self.addCleanup(data_patch.stop)
        question = mock.patch("ui.main_window.QMessageBox.question", return_value=QMessageBox.Yes)
        question.start()
        self.addCleanup(question.stop)
        warning = mock.patch("ui.main_window.QMessageBox.warning")
        warning.start()
        self.addCleanup(warning.stop)

    def create_window(self):
        window = MainWindow()
        self.addCleanup(window.close)
        return window

    def test_search_and_archive_visibility(self):
        database.add_project("Alpha")
        database.add_project("Beta")
        alpha = next(p for p in database.get_projects() if p["name"] == "Alpha")
        database.delete_project(alpha["id"])
        window = self.create_window()
        self.assertEqual(window.projects_table.rowCount(), 1)
        window.show_archived.setChecked(True)
        self.assertEqual(window.projects_table.rowCount(), 2)
        window.project_search.setText("alpha")
        self.assertEqual(window.projects_table.rowCount(), 1)
        self.assertIn("archived", window.projects_table.item(0, 0).text())

    def test_pause_resume_and_finish_through_dashboard(self):
        database.add_project("Work")
        project_id = database.get_projects()[0]["id"]
        window = self.create_window()
        with mock.patch("services.tracker.get_active_window_info", return_value=("Editor", "editor.exe", "Draft", "")):
            window.toggle_project_state(project_id)
            window.toggle_pause()
            self.assertTrue(window.tracker.is_paused)
            window.toggle_pause()
            self.assertFalse(window.tracker.is_paused)
        with mock.patch("ui.main_window.QInputDialog.getText", return_value=("done", True)):
            window.stop_timer()
        self.assertEqual(database.get_sessions(project_id)[0]["note"], "done")

    def test_exam_consent_to_clip_to_atomic_finish_through_dashboard(self):
        from tests.test_recording import FakeEncoder
        from services.recording import ExamRecordingService
        from ui.recording_dialogs import RecordingConsentDialog
        database.save_settings({"exam_recording_enabled": "1", "record_activity": "1"})
        database.add_project("Exam", mode="exam")
        project_id = database.get_projects()[0]["id"]
        backend = FakeEncoder()
        service = ExamRecordingService(backend=backend)
        self.addCleanup(service.timer.stop)
        with mock.patch("ui.main_window.ExamRecordingService", return_value=service):
            window = self.create_window()
        dialog = RecordingConsentDialog(window)
        dialog.consent_checkbox.setChecked(True)
        dialog.accept()
        with mock.patch("ui.main_window.RecordingConsentDialog", return_value=dialog), \
                mock.patch.object(dialog, "exec", return_value=1), \
                mock.patch("services.tracker.get_active_window_info", return_value=("Browser", "chrome.exe", "ChatGPT", "")):
            window.toggle_project_state(project_id)
        self.assertEqual(backend.starts, 1)
        self.assertTrue(window.recording_indicator.isVisible())
        window.finish_exam(project_id)
        backend.complete()
        self.assertFalse(window.recording_indicator.isVisible())
        self.assertEqual(database.get_project_by_id(project_id)["exam_completed"], 1)
        self.assertEqual(next(e for e in database.get_recording_events() if e["clip_path"])["status"], "Ready")

    def test_export_uses_selected_project_and_saved_folder(self):
        database.add_project("Project")
        window = self.create_window()
        window.projects_table.selectRow(0)
        database.set_setting("export_folder", self.folder.name)
        target = os.path.join(self.folder.name, "result.xlsx")
        with mock.patch("ui.main_window.QFileDialog.getSaveFileName", return_value=(target, "")) as save, \
                mock.patch.object(window, "start_export") as export:
            window.export_report()
        self.assertTrue(save.call_args.args[2].startswith(self.folder.name))
        self.assertEqual(export.call_args.args[1], database.get_projects()[0]["id"])

    def test_background_export_finishes_and_releases_its_thread(self):
        from services.exporter import export_to_excel
        database.add_project("Export")
        window = self.create_window()
        target = os.path.join(self.folder.name, "background.xlsx")
        with mock.patch("ui.main_window.QMessageBox.information"):
            window.start_export(export_to_excel, database.get_projects()[0]["id"], target)
            deadline = time.monotonic() + 5
            while window.export_thread is not None and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(0.02)
        self.assertIsNone(window.export_thread)
        self.assertTrue(os.path.isfile(target))

    def test_cancelled_onboarding_leaves_settings_unchanged(self):
        dialog = OnboardingDialog()
        dialog.university_input.setText("Dhaka University")
        dialog.name_input.setText("Amina")
        dialog.consent_checkbox.setChecked(True)
        dialog.reject()

        self.assertEqual(database.get_setting("onboarding_complete", "0"), "0")
        self.assertEqual(database.get_setting("university_name", ""), "")

    def test_onboarding_saves_trimmed_profile_after_consent(self):
        dialog = OnboardingDialog()
        dialog.university_input.setText("  Dhaka University  ")
        dialog.name_input.setText("  Amina  ")
        dialog.consent_checkbox.setChecked(True)
        dialog.accept()

        self.assertEqual(database.get_setting("university_name"), "Dhaka University")
        self.assertEqual(database.get_setting("display_name"), "Amina")
        self.assertEqual(database.get_setting("onboarding_complete"), "1")
        self.assertEqual(database.get_setting("record_activity"), "1")

    def test_refresh_preserves_selected_project_and_displays_batched_total(self):
        database.add_project("Alpha")
        database.add_project("Beta")
        projects = {project["name"]: project["id"] for project in database.get_projects()}
        session = database.create_session(projects["Beta"])
        database.update_session_status(session, "Completed", duration_seconds=90)

        window = MainWindow()
        self.addCleanup(window.close)
        beta_row = next(
            row for row in range(window.projects_table.rowCount())
            if window.projects_table.item(row, 0).data(Qt.UserRole) == projects["Beta"]
        )
        window.projects_table.selectRow(beta_row)
        window.refresh_projects_table()

        self.assertEqual(window.selected_project_id, projects["Beta"])
        self.assertEqual(window.projects_table.currentRow(), beta_row)
        self.assertEqual(window.projects_table.item(beta_row, 1).text(), "00:01:30")


if __name__ == "__main__":
    unittest.main()
