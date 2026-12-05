# -*- mode: python ; coding: utf-8 -*-
import os

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
APP_EXE_PATH = os.path.join(PROJECT_ROOT, "dist", "Rajon_Tracker.exe")
ICON_PATH = os.path.join(PROJECT_ROOT, "assets", "icons", "rajon_tracker.ico")


a = Analysis(
    ['setup_installer.py'],
    pathex=[],
    binaries=[],
    datas=[(APP_EXE_PATH, '.')],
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
