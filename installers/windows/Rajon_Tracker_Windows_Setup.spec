# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

PROJECT_ROOT = Path(SPECPATH).parents[1]
ICON_PATH = str(PROJECT_ROOT / "assets/icons/rajon_tracker.ico")


a = Analysis(
    [str(PROJECT_ROOT / 'installers/windows/setup_installer.py')],
    pathex=[],
    binaries=[],
    datas=[(str(PROJECT_ROOT / 'build/setup/payload.zip'), '.'),
           (str(PROJECT_ROOT / 'build/setup/release.json'), '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Rajon_Tracker_Windows_Setup',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[ICON_PATH],
)
