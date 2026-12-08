# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import sys
from PyInstaller.utils.hooks import copy_metadata
from PyInstaller.utils.win32.versioninfo import VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct

ROOT = Path(SPECPATH)
sys.path.insert(0, str(ROOT))
from config import APP_VERSION, APP_NAME
from services.video_encoder import ffmpeg_executable
version_tuple = tuple(int(part) for part in APP_VERSION.split('.')) + (0,)
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=version_tuple, prodvers=version_tuple, mask=0x3f,
                     flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
    kids=[StringFileInfo([StringTable('040904B0', [
        StringStruct('FileDescription', 'Rajon Tracker - Workflow and Time Tracker'),
        StringStruct('FileVersion', APP_VERSION), StringStruct('ProductVersion', APP_VERSION),
        StringStruct('ProductName', APP_NAME), StringStruct('OriginalFilename', 'Rajon_Tracker.exe'),
    ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])],
)
datas = [(str(ROOT / 'assets'), 'assets'),
         (ffmpeg_executable(), 'imageio_ffmpeg/binaries')]
for distribution in ('fpdf2', 'uharfbuzz', 'PySide6', 'imageio-ffmpeg'):
    datas += copy_metadata(distribution)

a = Analysis(
    [str(ROOT / 'main.py')], pathex=[str(ROOT)],
    binaries=[], datas=datas, hiddenimports=['uharfbuzz'],
    hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=['tkinter', 'pytest', 'PySide6.QtWebEngineCore',
              'PySide6.QtWebEngineWidgets', 'PySide6.QtQml', 'PySide6.QtQuick'],
    noarchive=False, optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name='Rajon_Tracker',
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False,
    icon=str(ROOT / 'assets' / 'icons' / 'rajon_tracker.ico'),
    version=version_info,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='Rajon_Tracker')
