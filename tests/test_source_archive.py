from pathlib import Path
import tempfile
import unittest
import zipfile


class SourceArchiveTests(unittest.TestCase):
    def test_source_archive_excludes_private_data_and_environments(self):
        from scripts.source_archive import build_source_archive
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ('main.py', 'README.md', 'docs/guide.md', 'docs/private.db',
                         'local-data/sample.xlsx', 'venv/private.py', '.git/config',
                         'services/tracker.py', 'services/__pycache__/tracker.pyc', '.env'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('sample', encoding='utf-8')
            output = root / 'dist/source.zip'
            build_source_archive(root, output)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(set(archive.namelist()), {
                    'Rajon_Tracker/main.py', 'Rajon_Tracker/README.md',
                    'Rajon_Tracker/docs/guide.md', 'Rajon_Tracker/services/tracker.py',
                })


if __name__ == '__main__':
    unittest.main()
