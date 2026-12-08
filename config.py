"""Application identity and paths; importing this module never writes to disk."""
import os
import sys
from pathlib import Path

BASE_DIR = str(Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)))
APP_VERSION = "1.2.0"
APP_NAME = "Rajon Tracker"
APP_DISPLAY_NAME = "Rajon Tracker - Workflow & Time Tracker"
APP_WINDOW_TITLE = "Rajon Tracker - Workflow & Time Tracker Dashboard"
APP_REPORT_TITLE = "Rajon Tracker Usage Report"
APP_REPORT_PREFIX = "Rajon_Tracker"
APP_EXECUTABLE_NAME = "Rajon_Tracker"
APP_ID = "rajon.tracker.1.0"
DEVELOPED_BY_TEXT = (
    "Developed by: Security & Automated Digital Forensics using Artificial "
    "Intelligence Research and Beyond Lab"
)

local_appdata_dir = os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local"))
APP_DATA_DIR = str(Path(os.environ.get("RAJON_TRACKER_DATA_DIR", os.path.join(local_appdata_dir, APP_NAME))).resolve())

DB_PATH = os.path.join(APP_DATA_DIR, "rajon_tracker.db")
ICON_PATH = os.path.join(BASE_DIR, "assets", "icons", "rajon_tracker.ico")
REPORT_LOGO_PATH = os.path.join(BASE_DIR, "assets", "icons", "rajon_tracker.png")


def ensure_app_storage():
    os.makedirs(APP_DATA_DIR, exist_ok=True)
    os.makedirs(os.path.join(APP_DATA_DIR, "exports"), exist_ok=True)


# Default settings
DEFAULT_SETTINGS = {
    "idle_timeout_minutes": "10",
    "export_folder": os.path.join(APP_DATA_DIR, "exports"),
    "start_with_windows": "0",
    "minimize_to_tray": "0",
    "activity_poll_seconds": "5",
    "theme": "dark",
    "university_name": "",
    "display_name": "",
    "onboarding_complete": "0",
    "record_activity": "1",
    "exam_recording_enabled": "0",
    "recording_keywords": "chatgpt, gemini, claude, copilot, deepseek, grok, google",
    "recording_clip_seconds": "30",
    "recording_storage_mb": "512",
    "recording_retention_days": "7",
}
