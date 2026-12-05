import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from installers.windows import setup_installer as installer


class InstallerFilesystemTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.paths = {
            "install_dir": self.root / "Programs" / "Rajon Tracker",
            "app_data_dir": self.root / "Data" / "Rajon Tracker",
        }
        self.archive = self.root / "payload.zip"

    def payload(self, content=b"new executable"):
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("Rajon_Tracker/Rajon_Tracker.exe", content)
            archive.writestr("Rajon_Tracker/_internal/asset.dat", b"asset")

    def test_upgrade_replaces_program_and_preserves_data(self):
        self.payload()
        self.paths["install_dir"].mkdir(parents=True)
        (self.paths["install_dir"] / "Rajon_Tracker.exe").write_bytes(b"old")
        self.paths["app_data_dir"].mkdir(parents=True)
        (self.paths["app_data_dir"] / "rajon_tracker.db").write_bytes(b"valuable")

        installer.install_payload(self.archive, self.paths)

        self.assertEqual((self.paths["install_dir"] / "Rajon_Tracker.exe").read_bytes(), b"new executable")
        self.assertEqual((self.paths["app_data_dir"] / "rajon_tracker.db").read_bytes(), b"valuable")
        self.assertTrue((self.paths["install_dir"] / "_internal" / "asset.dat").exists())

    def test_rejects_traversal_without_touching_existing_program(self):
        self.paths["install_dir"].mkdir(parents=True)
        (self.paths["install_dir"] / "Rajon_Tracker.exe").write_bytes(b"old")
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("Rajon_Tracker/Rajon_Tracker.exe", b"new")
            archive.writestr("../escape.txt", b"bad")

        with self.assertRaises(ValueError):
            installer.install_payload(self.archive, self.paths)

        self.assertEqual((self.paths["install_dir"] / "Rajon_Tracker.exe").read_bytes(), b"old")
        self.assertFalse((self.root / "escape.txt").exists())

    def test_setup_profile_only_written_when_present_and_does_not_replace(self):
        data = self.paths["app_data_dir"]
        installer.write_setup_profile(data, "University of Dhaka", "Amina")
        installer.write_setup_profile(data, "Other University", "Someone")
        self.assertEqual(json.loads((data / "onboarding.json").read_text(encoding="utf-8")),
                         {"university_name": "University of Dhaka", "display_name": "Amina"})

    def test_uninstall_removes_program_but_preserves_data(self):
        self.paths["install_dir"].mkdir(parents=True)
        self.paths["app_data_dir"].mkdir(parents=True)
        (self.paths["install_dir"] / "Rajon_Tracker.exe").write_bytes(b"app")
        (self.paths["app_data_dir"] / "rajon_tracker.db").write_bytes(b"data")

        installer.remove_program(self.paths)

        self.assertFalse(self.paths["install_dir"].exists())
        self.assertEqual((self.paths["app_data_dir"] / "rajon_tracker.db").read_bytes(), b"data")


if __name__ == "__main__":
    unittest.main()
