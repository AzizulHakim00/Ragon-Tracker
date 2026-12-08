"""Build the portable app, per-user setup, and checksum manifest on Windows."""
import ast
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


def read_version(path):
    for node in ast.parse(Path(path).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "APP_VERSION" for target in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("APP_VERSION is missing")


def create_portable_zip(app, archive):
    app, archive = Path(app), Path(archive)
    archive.parent.mkdir(parents=True, exist_ok=True)
    private_extensions = {".db", ".sqlite", ".sqlite3", ".xlsx", ".pdf", ".mp4", ".pfx", ".p12", ".key", ".log"}
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
        for path in sorted(app.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"Unexpected symbolic link in app bundle: {path}")
            if not path.is_file():
                continue
            if path.suffix.lower() in private_extensions:
                raise ValueError(f"Private data in app bundle: {path.name}")
            output.write(path, app.name + "/" + path.relative_to(app).as_posix())


def copy_dependency_notices(app):
    target = app / "third-party-licenses"
    target.mkdir(exist_ok=True)
    inventory = []
    for distribution in importlib.metadata.distributions():
        name = distribution.metadata["Name"]
        inventory.append({"name": name, "version": distribution.version})
        for file in distribution.files or []:
            if any("license" in part.lower() or "copying" in part.lower() for part in file.parts):
                source = Path(distribution.locate_file(file))
                if source.is_file():
                    destination = target / name / Path(*file.parts)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, destination)
    (app / "dependency-inventory.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")


def main():
    root = Path(__file__).resolve().parents[1]
    version = read_version(root / "config.py")
    build = root / "build"
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", str(dist),
               "--workpath", str(build / "pyinstaller")]
    subprocess.run(command + [str(root / "Rajon_Tracker.spec")], cwd=root, check=True)
    app = dist / "Rajon_Tracker"
    copy_dependency_notices(app)
    shutil.copyfile(root / "THIRD_PARTY_NOTICES.md", app / "THIRD_PARTY_NOTICES.md")
    portable = dist / f"Rajon_Tracker-{version}-Windows.zip"
    create_portable_zip(app, portable)
    setup = build / "setup"
    setup.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(portable, setup / "payload.zip")
    (setup / "release.json").write_text(json.dumps({"version": version}), encoding="utf-8")
    subprocess.run(command + [str(root / "installers/windows/Rajon_Tracker_Windows_Setup.spec")], cwd=root, check=True)
    installer = dist / "Rajon_Tracker_Windows_Setup.exe"
    checksums = []
    for path in (portable, installer):
        with path.open("rb") as stream:
            checksums.append(f"{hashlib.file_digest(stream, 'sha256').hexdigest()}  {path.name}")
    (dist / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
