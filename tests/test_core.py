import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest import mock

import database
from PySide6.QtWidgets import QApplication
from services import tracker as tracker_module


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db_patch = mock.patch.object(database, "DB_PATH", os.path.join(self.folder.name, "tracker.db"))
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        database.init_db()
        self.assertTrue(database.add_project("Research", mode="exam"))
        self.project_id = database.get_projects()[0]["id"]

    def test_checkpoint_survives_interrupted_recovery_and_exam_can_restart(self):
        session_id = database.create_session(self.project_id)
        database.update_session_status(session_id, "Active", duration_seconds=75)

        self.assertEqual(database.recover_interrupted_sessions(), 1)
        session = database.get_sessions(self.project_id)[0]
        self.assertEqual(session["duration_seconds"], 75)
        self.assertEqual(session["status"], "Interrupted")
        self.assertIsNotNone(session["end_time"])
        self.assertEqual(database.get_project_totals()[self.project_id], 75)
        self.assertEqual(database.get_project_by_id(self.project_id)["exam_completed"], 0)
        self.assertIsInstance(database.create_session(self.project_id), int)

    def test_exam_completion_and_session_finish_are_atomic(self):
        session_id = database.create_session(self.project_id)
        database.finish_session(session_id, 32, 0, "done", finish_exam=True)

        self.assertEqual(database.get_sessions(self.project_id)[0]["duration_seconds"], 32)
        self.assertEqual(database.get_project_by_id(self.project_id)["exam_completed"], 1)
        with self.assertRaises(ValueError):
            database.create_session(self.project_id)

    def test_active_project_cannot_be_deleted_and_history_is_archived(self):
        session_id = database.create_session(self.project_id)
        with self.assertRaises(ValueError):
            database.delete_project(self.project_id)
        self.assertIsNotNone(database.get_project_by_id(self.project_id))

        database.finish_session(session_id, 20, 0)
        database.delete_project(self.project_id)
        self.assertEqual(database.get_project_by_id(self.project_id)["is_active"], 0)
        self.assertEqual(database.get_sessions(self.project_id)[0]["duration_seconds"], 20)

    def test_foreign_keys_and_default_task_type_are_valid(self):
        session_id = database.create_session(self.project_id)
        with closing(database.get_connection()) as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            task_id = conn.execute("SELECT task_type_id FROM sessions WHERE id=?", (session_id,)).fetchone()[0]
            self.assertIsNotNone(conn.execute("SELECT 1 FROM task_types WHERE id=?", (task_id,)).fetchone())

    def test_settings_save_and_backup_preserve_values(self):
        database.save_settings({"university_name": "Dhaka University", "record_activity": "0"})
        target = os.path.join(self.folder.name, "snapshot.db")
        database.backup_database(target)
        with closing(sqlite3.connect(target)) as conn:
            self.assertEqual(conn.execute("SELECT value FROM settings WHERE key='university_name'").fetchone()[0], "Dhaka University")
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")


class LegacyMigrationTests(unittest.TestCase):
    def test_existing_schema_and_session_history_survive_init(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "old.db")
            with closing(sqlite3.connect(path)) as conn:
                conn.execute("CREATE TABLE projects (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, description TEXT, is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT)")
                conn.execute("CREATE TABLE task_types (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT)")
                conn.execute("CREATE TABLE sessions (id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, task_type_id INTEGER NOT NULL, start_time TEXT NOT NULL, end_time TEXT, duration_seconds INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL, is_auto_paused INTEGER NOT NULL DEFAULT 0, idle_seconds INTEGER NOT NULL DEFAULT 0, note TEXT, created_at TEXT NOT NULL)")
                conn.execute("INSERT INTO projects (id,name,created_at) VALUES (1,'Old','2024-01-01T00:00:00')")
                conn.execute("INSERT INTO sessions (id,project_id,task_type_id,start_time,end_time,duration_seconds,status,created_at) VALUES (1,1,0,'2024-01-01T00:00:00','2024-01-01T00:00:30',30,'Completed','2024-01-01T00:00:00')")
                conn.commit()
            with mock.patch.object(database, "DB_PATH", path):
                database.init_db()
                self.assertEqual(database.get_sessions(1)[0]["duration_seconds"], 30)
                self.assertEqual(database.get_project_by_id(1)["mode"], "normal")
                with closing(database.get_connection()) as conn:
                    self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])


class FakeClock:
    def __init__(self):
        self.value = 1000.0

    def now(self):
        return self.value


class TrackerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        DatabaseTests.setUp(self)
        self.clock = FakeClock()
        self.clock_patch = mock.patch.object(tracker_module.time, "monotonic", self.clock.now)
        self.clock_patch.start()
        self.addCleanup(self.clock_patch.stop)
        self.wall_patch = mock.patch.object(tracker_module.time, "time", self.clock.now)
        self.wall_patch.start()
        self.addCleanup(self.wall_patch.stop)
        self.window_patch = mock.patch.object(tracker_module, "get_active_window_info",
                                        return_value=("Editor", "editor.exe", "Draft", ""))
        self.window_patch.start()
        self.addCleanup(self.window_patch.stop)
        self.service = tracker_module.TrackerService()
        self.addCleanup(self.service.tick_timer.stop)

    def test_checkpointed_time_counts_once_and_survives_stop(self):
        self.service.start_session(self.project_id)
        self.clock.value += 7
        self.assertEqual(self.service.checkpoint(), 7)
        self.assertEqual(database.get_project_totals()[self.project_id], 7)
        self.assertEqual(self.service.project_total_seconds(self.project_id), 7)
        self.clock.value += 3
        self.assertEqual(self.service.current_elapsed_seconds(), 10)
        self.service.stop_session()
        self.assertEqual(database.get_project_total_time(self.project_id), 10)

    def test_disabled_activity_never_reads_the_foreground_window(self):
        database.set_setting("record_activity", "0")
        self.window_patch.stop()
        with mock.patch.object(tracker_module, "get_active_window_info") as read_window:
            self.service.start_session(self.project_id)
            self.clock.value += 6
            self.service._tick()
            self.service.stop_session()
            read_window.assert_not_called()
        with closing(database.get_connection()) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM activity_logs").fetchone()[0], 0)

    def test_tick_checkpoints_without_an_explicit_pause(self):
        self.service.start_session(self.project_id)
        self.clock.value += 7
        with mock.patch.object(tracker_module, "get_idle_duration_seconds", return_value=0):
            self.service._tick()
        self.assertEqual(database.get_sessions(self.project_id)[0]["duration_seconds"], 7)
        database.recover_interrupted_sessions()
        self.assertEqual(database.get_sessions(self.project_id)[0]["duration_seconds"], 7)

    def test_wall_clock_change_does_not_change_elapsed_time(self):
        self.service.start_session(self.project_id)
        self.clock.value += 5
        with mock.patch.object(tracker_module.time, "time", return_value=-100_000):
            self.assertEqual(self.service.current_elapsed_seconds(), 5)

    def test_runtime_toggle_closes_segment_and_stops_sampling(self):
        self.service.start_session(self.project_id)
        self.clock.value += 3
        database.set_setting("record_activity", "0")
        self.service.refresh_privacy_settings()
        with mock.patch.object(tracker_module, "get_active_window_info") as read_window:
            self.service._observe_foreground()
            read_window.assert_not_called()
        self.assertIsNone(self.service.current_log_id)

    def test_different_process_with_the_same_title_creates_new_segment(self):
        self.service.start_session(self.project_id)
        with mock.patch.object(tracker_module, "get_active_window_info", return_value=("Other", "other.exe", "Draft", "")):
            self.service._observe_foreground()
        with closing(database.get_connection()) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM activity_logs").fetchone()[0], 2)

    def test_finishing_exam_uses_atomic_database_operation(self):
        self.service.start_session(self.project_id)
        self.clock.value += 8
        self.service.stop_session("done", finish_exam=True)
        self.assertEqual(database.get_project_by_id(self.project_id)["exam_completed"], 1)
        self.assertEqual(database.get_sessions(self.project_id)[0]["duration_seconds"], 8)

    def test_failed_finish_keeps_session_running(self):
        self.service.start_session(self.project_id)
        with mock.patch.object(database, "finish_session", side_effect=sqlite3.OperationalError("disk full")):
            with self.assertRaises(sqlite3.OperationalError):
                self.service.stop_session(finish_exam=True)
        self.assertTrue(self.service.is_running)
        self.assertEqual(database.get_sessions(self.project_id)[0]["status"], "Active")

    def test_idle_closes_activity_without_counting_idle_as_work(self):
        self.service.start_session(self.project_id)
        self.clock.value += 70
        with mock.patch.object(tracker_module, "get_idle_duration_seconds", return_value=65), \
             mock.patch.object(tracker_module, "get_setting", return_value="1"):
            self.service._tick()
        self.assertTrue(self.service.is_paused)
        self.assertEqual(self.service.current_elapsed_seconds(), 5)
        self.assertEqual(database.get_sessions(self.project_id)[0]["idle_seconds"], 65)
        with closing(database.get_connection()) as conn:
            activity_seconds = conn.execute("SELECT SUM(duration_seconds) FROM activity_logs").fetchone()[0]
        self.assertLessEqual(activity_seconds, 5)


if __name__ == "__main__":
    unittest.main()
