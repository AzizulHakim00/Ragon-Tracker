import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import build_release, build_msix


class PackagingTests(unittest.TestCase):
    def test_version_reads_literal_without_importing_config(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "config.py"
            source.write_text('APP_VERSION = "1.1.0"\nraise RuntimeError("must not import")\n', encoding="utf-8")
            self.assertEqual(build_release.read_version(source), "1.1.0")

    def test_portable_zip_contains_directory_and_no_user_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = root / "Rajon_Tracker"
            app.mkdir()
            (app / "Rajon_Tracker.exe").write_bytes(b"app")
            (app / "_internal").mkdir()
            (app / "_internal" / "library.dll").write_bytes(b"dll")
            archive = root / "portable.zip"
            build_release.create_portable_zip(app, archive)
            with zipfile.ZipFile(archive) as package:
                self.assertEqual(set(package.namelist()), {
                    "Rajon_Tracker/Rajon_Tracker.exe", "Rajon_Tracker/_internal/library.dll"})

    def test_msix_manifest_escapes_xml_and_declares_full_trust(self):
        manifest = build_msix.make_manifest(
            identity_name="Lab.RajonTracker", publisher="CN=Lab & Research",
            publisher_display_name="Lab & Research", display_name="Rajon Tracker",
            version="1.1.0.0")
        self.assertIn('Publisher="CN=Lab &amp; Research"', manifest)
        self.assertIn('Name="runFullTrust"', manifest)
        self.assertIn('Executable="Rajon_Tracker.exe"', manifest)
        self.assertIn('Version="1.1.0.0"', manifest)

    def test_msix_rejects_fake_or_missing_identity(self):
        for identity in ("", "CHANGEME", "YourCompany.App"):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                build_msix.make_manifest(identity, "CN=Publisher", "Publisher", "Rajon Tracker", "1.1.0.0")
        with self.assertRaises(ValueError):
            build_msix.make_manifest("Lab.App", "CN=Lab", "Lab", "Rajon Tracker", "1.1.0")


if __name__ == "__main__":
    unittest.main()
