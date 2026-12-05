"""Build a shareable source archive from an explicit source-only allowlist."""
from pathlib import Path
import zipfile

ROOT_FILES = {
    '.gitignore', '.gitattributes', 'README.md', 'CONTRIBUTING.md', 'SECURITY.md',
    'CHANGELOG.md', 'THIRD_PARTY_NOTICES.md', 'LICENSE', 'LICENSE.md', 'LICENSE.txt',
    'config.py', 'database.py', 'main.py', 'make_ico.py', 'Rajon_Tracker.spec',
    'pyproject.toml', 'requirements.txt', 'requirements-dev.txt', 'requirements-lock.txt',
}
SOURCE_DIRS = {'.github', 'assets', 'docs', 'installers', 'packaging', 'scripts', 'services', 'tests', 'ui', 'licenses'}
PRIVATE_SUFFIXES = {'.db', '.sqlite', '.sqlite3', '.xlsx', '.pdf', '.pfx', '.p12', '.pem', '.key', '.pyc', '.pyo', '.exe', '.zip', '.log'}


def build_source_archive(root: Path, output: Path) -> Path:
    root = root.resolve()
    files = [root / name for name in ROOT_FILES if (root / name).is_file()]
    for directory in sorted(SOURCE_DIRS):
        path = root / directory
        if path.is_dir():
            files.extend(path.rglob('*'))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(files):
            relative = path.relative_to(root)
            if not path.is_file() or path.is_symlink() or '__pycache__' in relative.parts:
                continue
            if path.suffix.lower() in PRIVATE_SUFFIXES or path.name.startswith('.env'):
                continue
            if not path.resolve().is_relative_to(root):
                raise ValueError(f'Source path escapes repository: {relative}')
            archive.write(path, 'Rajon_Tracker/' + relative.as_posix())
    return output


if __name__ == '__main__':
    import sys
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from config import APP_VERSION
    result = build_source_archive(root, root / 'dist' / f'Rajon_Tracker-{APP_VERSION}-source.zip')
    print(result)
