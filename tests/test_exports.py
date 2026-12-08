"""Reports must preserve text and never interpret captured titles as formulas."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import openpyxl
import database
from services import exporter


class ExportTests(unittest.TestCase):
    def test_pdf_text_preserves_university_scripts(self):
        self.assertEqual(exporter.safe_pdf_text('Université — ঢাকা'), 'Université — ঢাকা')

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.db_patch = patch.object(database, 'DB_PATH', str(self.root / 'test.db'))
        self.db_patch.start()
        database.init_db()
        database.add_project('=1+1', 'Formula-like project name')
        self.project = database.get_projects()[0]['id']
        database.set_setting('university_name', 'Example University')
        sid = database.create_session(self.project)
        database.update_session_status(sid, 'Completed', duration_seconds=65, end_time='2026-09-23T10:01:05')
        conn = database.get_connection()
        conn.execute('UPDATE sessions SET note=? WHERE id=?', ('=HYPERLINK("https://example.org")', sid))
        conn.commit()
        conn.close()
        self.sid = sid

    def tearDown(self):
        self.db_patch.stop()
        self.folder.cleanup()

    def test_spreadsheet_formula_like_values_stay_literal(self):
        event_id = database.create_recording_event(self.sid, "=trigger", "=window", "chrome.exe", "screen",
                                                  "2026-12-08T10:00:00", "clip.mp4")
        database.update_recording_event(event_id, "Failed", detail="Synthetic failure")
        path = self.root / 'report.xlsx'
        exporter.export_to_excel(self.project, path)
        workbook = openpyxl.load_workbook(path)
        values = [cell for sheet in workbook for row in sheet for cell in row if cell.value is not None]
        self.assertFalse(any(cell.data_type == 'f' for cell in values))
        self.assertIn('=1+1', [cell.value for cell in values])
        self.assertIn('Example University', [cell.value for cell in values])
        self.assertIn("Exam Events", workbook.sheetnames)
        self.assertIn("=trigger", [cell.value for cell in values])
        workbook.close()

    def test_unknown_project_is_not_exported_as_empty_success(self):
        with self.assertRaises(ValueError):
            exporter.export_to_excel(9999, self.root / 'missing.xlsx')

    def test_write_failure_is_reported_to_the_caller(self):
        with self.assertRaises(OSError):
            exporter.export_to_excel(self.project, self.root / 'missing' / 'report.xlsx')

    def test_pdf_supports_unicode_and_many_rows(self):
        database.set_setting('university_name', 'Université — ঢাকা বিশ্ববিদ্যালয়')
        conn = database.get_connection()
        for i in range(45):
            conn.execute('INSERT INTO activity_logs (session_id,app_name,window_title,start_time,end_time,duration_seconds,created_at) VALUES (?,?,?,?,?,?,?)',
                         (self.sid, 'Editor', 'Long document title ' * 8 + str(i), '2026-09-23T10:00:00', '2026-09-23T10:00:01', 1, '2026-09-23T10:00:00'))
        conn.commit()
        conn.close()
        path = self.root / 'unicode.pdf'
        self.assertEqual(str(exporter.export_to_pdf(self.project, path)), str(path))
        self.assertTrue(path.read_bytes().startswith(b'%PDF'))
        self.assertGreater(path.stat().st_size, 5000)


if __name__ == '__main__':
    unittest.main()
