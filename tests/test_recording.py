"""Recording policy tests use synthetic foreground data and a fake encoder."""
import datetime
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

import config
import database
from services.recording import ExamRecordingService, keywords_from_text, matching_rule
from ui.recording_dialogs import RecordingConsentDialog


class FakeScreen:
    def name(self):
        return "Synthetic screen"


class FakeEncoder(QObject):
    finished = Signal(str, float, str)

    def __init__(self):
        super().__init__()
        self.path = None
        self.starts = 0
        self.stops = 0

    def start(self, screen, path):
        self.starts += 1
        self.path = Path(path)
        self.path.write_bytes(b"synthetic encoder output")

    def stop(self):
        self.stops += 1

    def complete(self, error=""):
        self.finished.emit(str(self.path), 3.0, error)


class RecordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        for target, name, value in (
            (database, "DB_PATH", str(Path(self.folder.name) / "test.db")),
            (config, "APP_DATA_DIR", self.folder.name),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        database.init_db()
        database.save_settings({"exam_recording_enabled": "1", "record_activity": "1"})
        database.add_project("Exam", mode="exam")
        self.project = database.get_projects()[0]["id"]
        self.session = database.create_session(self.project)
        self.backend = FakeEncoder()
        self.service = ExamRecordingService(backend=self.backend)
        self.addCleanup(self.service.timer.stop)
        self.consent = datetime.datetime.now().isoformat()
        self.screen = FakeScreen()

    def arm(self):
        self.service.arm(self.session, self.screen, self.consent)

    def trigger(self):
        self.service.observe("Chrome", "chrome.exe", "ChatGPT - Google Chrome", "")

    def clips(self):
        return [row for row in database.get_recording_events() if row["clip_path"]]

    def test_no_capture_before_consent_or_for_safe_titles(self):
        self.trigger()
        self.assertEqual(self.backend.starts, 0)
        with self.assertRaises(ValueError):
            self.service.arm(self.session, self.screen, "")
        self.arm()
        self.service.observe("Editor", "editor.exe", "Exam questions", "")
        self.assertEqual(self.backend.starts, 0)

    def test_setting_disabled_prevents_arming(self):
        database.set_setting("exam_recording_enabled", "0")
        with self.assertRaises(ValueError):
            self.arm()

    def test_normal_project_cannot_be_monitored(self):
        database.finish_session(self.session, 0)
        database.add_project("Normal")
        normal = next(p for p in database.get_projects() if p["name"] == "Normal")
        session = database.create_session(normal["id"])
        with self.assertRaises(ValueError):
            self.service.arm(session, self.screen, self.consent)

    def test_trigger_finalizes_file_and_keeps_consent(self):
        self.arm()
        self.trigger()
        self.assertEqual(self.backend.starts, 1)
        self.service._stop_clip()
        self.assertEqual(self.clips()[0]["status"], "Finalizing")
        self.backend.complete()
        event = self.clips()[0]
        self.assertEqual(event["status"], "Ready")
        self.assertEqual(event["consent_at"], self.consent)
        self.assertEqual(Path(event["clip_path"]).read_bytes(), b"synthetic encoder output")

    def test_matching_extends_clip_but_caps_it_at_120_seconds(self):
        self.arm()
        with patch("services.recording.time.monotonic", return_value=100):
            self.trigger()
        with patch("services.recording.time.monotonic", return_value=215):
            self.trigger()
        self.assertEqual(self.service.deadline, 220)
        self.assertEqual(self.backend.starts, 1)
        with patch("services.recording.time.monotonic", return_value=220):
            self.service._check_limits()
        self.assertEqual(self.backend.stops, 1)

    def test_revoking_activity_stops_capture_and_prevents_retrigger(self):
        self.arm()
        self.trigger()
        database.set_setting("record_activity", "0")
        self.service._check_limits()
        self.backend.complete()
        self.trigger()
        self.assertIsNone(self.service.session_id)
        self.assertEqual(self.backend.starts, 1)

    def test_pause_finishes_current_clip_and_resume_allows_next(self):
        self.arm()
        self.trigger()
        self.service.pause()
        self.backend.complete()
        self.trigger()
        self.assertEqual(self.backend.starts, 1)
        self.service.resume()
        self.trigger()
        self.assertEqual(self.backend.starts, 2)

    def test_student_stop_is_audited_and_no_capture_continues(self):
        self.arm()
        self.trigger()
        self.service.disarm("Monitoring stopped by student")
        self.backend.complete()
        self.trigger()
        self.assertEqual(self.backend.starts, 1)
        self.assertIn("Monitoring stopped by student", [e["rule"] for e in database.get_recording_events()])

    def test_encoder_error_marks_failed_and_disarms(self):
        self.arm()
        self.trigger()
        self.backend.complete("Screen access denied")
        self.assertEqual(self.clips()[0]["status"], "Failed")
        self.assertIn("denied", self.clips()[0]["detail"])
        self.assertIsNone(self.service.session_id)
        self.assertFalse(self.backend.path.exists())

    def test_storage_limit_stops_and_prevents_new_recording(self):
        self.arm()
        with patch.object(self.service, "_storage_used", return_value=self.service.storage_bytes):
            self.trigger()
        self.assertEqual(self.backend.starts, 0)
        self.assertIsNone(self.service.session_id)

    def test_interrupted_recording_is_marked_on_startup(self):
        self.arm()
        self.trigger()
        database.recover_interrupted_sessions()
        self.assertEqual(self.clips()[0]["status"], "Interrupted")

    def test_retention_expires_old_clip_and_preserves_event(self):
        self.arm()
        self.trigger()
        self.service._stop_clip()
        self.backend.complete()
        event = self.clips()[0]
        conn = database.get_connection()
        with conn:
            conn.execute("UPDATE recording_events SET occurred_at='2020-01-01T00:00:00' WHERE id=?", (event["id"],))
        conn.close()
        self.service._expire_clips()
        self.assertFalse(Path(event["clip_path"]).exists())
        self.assertEqual(self.clips()[0]["status"], "Expired")

    def test_retention_cannot_delete_an_external_file(self):
        self.arm()
        outside = Path(self.folder.name) / "outside.mp4"
        outside.write_bytes(b"keep")
        event_id = database.create_recording_event(self.session, "test", "", "", "test", self.consent, outside)
        database.update_recording_event(event_id, "Ready")
        conn = database.get_connection()
        with conn:
            conn.execute("UPDATE recording_events SET occurred_at='2020-01-01T00:00:00' WHERE id=?", (event_id,))
        conn.close()
        with self.assertRaises(ValueError):
            self.service._expire_clips()
        self.assertEqual(outside.read_bytes(), b"keep")

    def test_consent_dialog_requires_explicit_checkbox(self):
        dialog = RecordingConsentDialog()
        dialog.accept()
        self.assertEqual(dialog.result(), 0)
        self.assertEqual(dialog.consent_at, "")
        dialog.consent_checkbox.setChecked(True)
        dialog.accept()
        self.assertEqual(dialog.result(), 1)
        self.assertTrue(dialog.consent_at)

    def test_keyword_normalization_and_matching(self):
        words = keywords_from_text(" ChatGPT, GOOGLE\nchatgpt, ")
        self.assertEqual(words, ("chatgpt", "google"))
        self.assertEqual(matching_rule(words, "chrome.exe", "CHATGPT"), "chatgpt")
        self.assertEqual(matching_rule(words, "editor.exe", "Exam"), "")
        self.assertEqual(matching_rule(("google",), "chrome.exe", "Exam questions - Google Chrome"), "")
        self.assertEqual(matching_rule(("google",), "chrome.exe", "Google Search - Google Chrome"), "google")
