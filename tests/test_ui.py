import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import database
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
        self.assertEqual(window.projects_table.item(beta_row, 2).text(), "00:01:30")


if __name__ == "__main__":
    unittest.main()
