"""Runtime tests never open the user's profile or database."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


class RuntimeTests(unittest.TestCase):
    def test_import_config_does_not_create_storage(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / 'new-profile'
            env = dict(os.environ, RAJON_TRACKER_DATA_DIR=str(target))
            result = subprocess.run(
                [sys.executable, '-B', '-c', 'import config; print(config.APP_DATA_DIR)'],
                env=env, capture_output=True, text=True, check=True,
            )
            self.assertEqual(Path(result.stdout.strip()).resolve(), target.resolve())
            self.assertFalse(target.exists())

    def test_installer_profile_is_only_a_prefill_not_consent(self):
        import config
        import database
        from services.runtime import load_setup_profile
        with tempfile.TemporaryDirectory() as root:
            with patch.object(config, 'APP_DATA_DIR', root), patch.object(database, 'DB_PATH', str(Path(root) / 'test.db')):
                database.init_db()
                (Path(root) / 'onboarding.json').write_text(json.dumps({
                    'university_name': '  Example University  ', 'display_name': '  Ada  '
                }), encoding='utf-8')
                self.assertEqual(load_setup_profile(), {'university_name': 'Example University', 'display_name': 'Ada'})
                self.assertNotEqual(database.get_setting('onboarding_complete'), '1')

    def test_malformed_setup_profile_is_ignored(self):
        import config
        from services.runtime import load_setup_profile
        with tempfile.TemporaryDirectory() as root, patch.object(config, 'APP_DATA_DIR', root):
            (Path(root) / 'onboarding.json').write_text('["wrong shape"]', encoding='utf-8')
            self.assertEqual(load_setup_profile(), {})


if __name__ == '__main__':
    unittest.main()
