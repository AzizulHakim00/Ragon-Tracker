"""Per-user Windows setup for a frozen Rajon Tracker directory payload."""

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
import winreg
import zipfile
from pathlib import Path, PurePosixPath

APP_NAME = "Rajon Tracker"
APP_EXE_NAME = "Rajon_Tracker.exe"
UNINSTALL_EXE_NAME = "Rajon_Tracker_Uninstall.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Rajon Tracker"


def bundle_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def resolve_paths() -> dict[str, Path]:
    local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    roaming = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    install = local / "Programs" / APP_NAME
    menu = roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
    return {
        "install_dir": install,
        "app_data_dir": local / APP_NAME,
        "start_menu_dir": menu,
        "app_shortcut": menu / f"{APP_NAME}.lnk",
        "uninstall_shortcut": menu / f"Uninstall {APP_NAME}.lnk",
        "desktop_shortcut": Path.home() / "Desktop" / f"{APP_NAME}.lnk",
    }


def _safe_members(archive: zipfile.ZipFile):
    for info in archive.infolist():
        member = PurePosixPath(info.filename)
        if (member.is_absolute() or ".." in member.parts or "\\" in info.filename
                or ":" in info.filename or not member.parts
                or member.parts[0] != "Rajon_Tracker"
                or ((info.external_attr >> 16) & 0o170000) == 0o120000):
            raise ValueError(f"Unsafe payload member: {info.filename}")
        yield info, member


def install_payload(archive_path: Path, paths: dict[str, Path]) -> None:
    """Stage a complete app, then switch directories; never touch user data."""
    install_dir = paths["install_dir"]
    install_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="rajon-setup-", dir=install_dir.parent))
    backup = install_dir.parent / f".{install_dir.name}-backup-{uuid.uuid4().hex}"
    moved_old = False
    installed_new = False
    try:
        with zipfile.ZipFile(archive_path) as archive:
            members = list(_safe_members(archive))
            if not any(str(member) == "Rajon_Tracker/Rajon_Tracker.exe" for _, member in members):
                raise ValueError("Payload has no Rajon_Tracker.exe")
            for info, member in members:
                target = staging.joinpath(*member.parts[1:])
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info) as source, target.open("wb") as destination:
                        shutil.copyfileobj(source, destination)
        if install_dir.exists():
            os.replace(install_dir, backup)
            moved_old = True
        try:
            os.replace(staging, install_dir)
            installed_new = True
        except OSError:
            if moved_old:
                os.replace(backup, install_dir)
                moved_old = False
            raise
        if moved_old:
            shutil.rmtree(backup)
    finally:
        if not installed_new and staging.exists():
            shutil.rmtree(staging)


def write_setup_profile(data_dir: Path, university_name: str, display_name: str) -> None:
    university_name = university_name.strip()
    if not university_name:
        raise ValueError("University name is required")
    data_dir.mkdir(parents=True, exist_ok=True)
    profile = data_dir / "onboarding.json"
    if profile.exists():
        return
    staged = profile.with_name(profile.name + ".tmp")
    try:
        staged.write_text(json.dumps({"university_name": university_name,
                                      "display_name": display_name.strip()}, ensure_ascii=False), encoding="utf-8")
        os.replace(staged, profile)
    finally:
        staged.unlink(missing_ok=True)


def remove_program(paths: dict[str, Path]) -> None:
    """Remove installed program files only; preserve user data and exports."""
    if paths["install_dir"].exists():
        shutil.rmtree(paths["install_dir"])


def _ps(value: str | Path) -> str:
    return str(value).replace("'", "''")


def create_shortcut(path: Path, target: Path, arguments: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    command = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('" + _ps(path)
               + "');$s.TargetPath='" + _ps(target) + "';$s.WorkingDirectory='"
               + _ps(target.parent) + "';$s.Arguments='" + _ps(arguments)
               + "';$s.IconLocation='" + _ps(target) + ",0';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _version() -> str:
    return json.loads((bundle_dir() / "release.json").read_text(encoding="utf-8"))["version"]


def register_uninstaller(paths: dict[str, Path]) -> None:
    uninstall = paths["install_dir"] / UNINSTALL_EXE_NAME
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        values = {
            "DisplayName": APP_NAME,
            "DisplayVersion": _version(),
            "Publisher": "Rajon Tracker",
            "InstallLocation": str(paths["install_dir"]),
            "DisplayIcon": str(paths["install_dir"] / APP_EXE_NAME),
            "UninstallString": f'"{uninstall}" --uninstall',
            "QuietUninstallString": f'"{uninstall}" --uninstall --silent',
        }
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)


def _ensure_not_running() -> None:
    result = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {APP_EXE_NAME}", "/FO", "CSV", "/NH"],
                            capture_output=True, text=True, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if APP_EXE_NAME.lower() in result.stdout.lower():
        raise RuntimeError("Close Rajon Tracker before installing or uninstalling.")


def install(university_name: str = "", display_name: str = "") -> Path:
    paths = resolve_paths()
    _ensure_not_running()
    install_payload(bundle_dir() / "payload.zip", paths)
    if university_name:
        write_setup_profile(paths["app_data_dir"], university_name, display_name)
    if getattr(sys, "frozen", False):
        shutil.copy2(Path(sys.executable), paths["install_dir"] / UNINSTALL_EXE_NAME)
        register_uninstaller(paths)
    create_shortcut(paths["app_shortcut"], paths["install_dir"] / APP_EXE_NAME)
    create_shortcut(paths["desktop_shortcut"], paths["install_dir"] / APP_EXE_NAME)
    if getattr(sys, "frozen", False):
        create_shortcut(paths["uninstall_shortcut"], paths["install_dir"] / UNINSTALL_EXE_NAME, "--uninstall")
    return paths["install_dir"]


def uninstall() -> None:
    paths = resolve_paths()
    _ensure_not_running()
    for shortcut in (paths["app_shortcut"], paths["desktop_shortcut"], paths["uninstall_shortcut"]):
        shortcut.unlink(missing_ok=True)
    if paths["start_menu_dir"].exists():
        paths["start_menu_dir"].rmdir()
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except FileNotFoundError:
        pass
    if getattr(sys, "frozen", False) and Path(sys.executable).parent == paths["install_dir"]:
        command = "Start-Sleep -Seconds 2; Remove-Item -LiteralPath '" + _ps(paths["install_dir"]) + "' -Recurse -Force"
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", command],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        remove_program(paths)


def _wizard() -> tuple[str, str] | None:
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title("Rajon Tracker Setup")
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=24)
    frame.grid()
    ttk.Label(frame, text="Install Rajon Tracker", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
    ttk.Label(frame, text="During active sessions, this app records foreground application and window titles.\nData stays on this computer; review the privacy policy before use.", wraplength=450).grid(row=1, column=0, columnspan=2, pady=(12, 18), sticky="w")
    university = tk.StringVar()
    name = tk.StringVar()
    ttk.Label(frame, text="University (required)").grid(row=2, column=0, sticky="w")
    ttk.Entry(frame, textvariable=university, width=43).grid(row=2, column=1, padx=8)
    ttk.Label(frame, text="Your name (optional)").grid(row=3, column=0, sticky="w", pady=8)
    ttk.Entry(frame, textvariable=name, width=43).grid(row=3, column=1, padx=8)
    ttk.Label(frame, text="Independent users may enter Independent. You can change this later.").grid(row=4, column=0, columnspan=2, sticky="w")
    error = tk.StringVar()
    ttk.Label(frame, textvariable=error, foreground="red").grid(row=5, column=0, columnspan=2, sticky="w")
    result = []

    def accept():
        if not university.get().strip():
            error.set("Enter a university or Independent.")
            return
        result.append((university.get().strip(), name.get().strip()))
        root.destroy()

    ttk.Button(frame, text="Install", command=accept).grid(row=6, column=1, sticky="e", pady=(10, 0))
    root.mainloop()
    return result[0] if result else None


def main() -> int:
    silent = "--silent" in sys.argv
    try:
        if "--uninstall" in sys.argv:
            uninstall()
            message = "Rajon Tracker was removed. Your data remains in Local AppData."
        else:
            answers = ("", "") if silent else _wizard()
            if answers is None:
                return 1
            install(*answers)
            message = "Rajon Tracker is installed. Open it from the Start menu."
        if not silent:
            ctypes.windll.user32.MessageBoxW(None, message, "Rajon Tracker Setup", 0x40)
        return 0
    except Exception as exc:
        if not silent:
            ctypes.windll.user32.MessageBoxW(None, str(exc), "Rajon Tracker Setup failed", 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
