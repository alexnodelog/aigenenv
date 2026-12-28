"""Makes two releases of a small PySide6 app and of a small Electron app, and gives them to scripts/try_installer.py.

    uv run --no-project --python 3.13 tests/pc/try_installers.py <empty folder>

For a computer of GitHub's: the apps are really installed and removed.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "try_installer.py"
WINDOWS, MACOS = sys.platform == "win32", sys.platform == "darwin"
VERSIONS = ("0.1.0", "0.2.0")
PYSIDE = '''
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QLabel
VERSION = "{version}"
if "--self-check" in sys.argv:
    app = QApplication([])
    Path(sys.argv[-1]).write_text("한글 메모 " + VERSION, encoding="utf-8")
    sys.exit(0)
if "{version}" == "9.9.9":
    raise RuntimeError("a file is missing")
app = QApplication([])
data = Path.home() / "pyside-memo-data"
data.mkdir(exist_ok=True)
(data / "memo.db").write_text("x")
label = QLabel("한글 메모")
label.setWindowTitle("Pyside Memo")
label.show()
sys.exit(app.exec())
'''
INNO = r'''
[Setup]
AppId=aigenenv-pyside-memo
AppName=Pyside Memo
AppVersion={#AppVersion}
DefaultDirName={autopf}\Pyside Memo
PrivilegesRequired=lowest
OutputDir=.
OutputBaseFilename=pyside-{#AppVersion}-setup
[Files]
Source: "dist\Pyside Memo\*"; DestDir: "{app}"; Flags: recursesubdirs
[Icons]
Name: "{autoprograms}\Pyside Memo"; Filename: "{app}\Pyside Memo.exe"
[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usPostUninstall then
    if SuppressibleMsgBox('Delete your data too?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      DelTree(ExpandConstant('{%USERPROFILE}\pyside-memo-data'), True, True, True);
end;
'''
ELECTRON = '''
const { app, BrowserWindow } = require("electron");
const fs = require("node:fs");
if (process.argv.includes("--self-check")) {
  app.whenReady().then(() => { fs.writeSync(1, "Electron Memo " + app.getVersion() + "\\n"); app.exit(0); });
} else app.whenReady().then(() => new BrowserWindow({ title: "Electron Memo" }).loadURL("data:text/html,<title>Electron Memo</title>"));
app.on("window-all-closed", () => app.quit());
'''


def run(*command, folder: Path) -> None:
    subprocess.run([str(part) for part in command], cwd=folder, check=True)


def pyside(folder: Path, version: str) -> Path:
    (folder / "main.py").write_text(PYSIDE.replace("{version}", version), encoding="utf-8")
    run("uv", "run", "--no-project", "--python", "3.13", "--with", "pyinstaller", "--with", "pyside6-essentials",
        "pyinstaller", "--noconfirm", "--clean", "--windowed", "--name", "Pyside Memo", "main.py", folder=folder)
    if WINDOWS:
        (folder / "windows.iss").write_text(INNO, encoding="utf-8")
        run(Path(os.environ["ProgramFiles"]) / "Inno Setup 7" / "ISCC.exe", "/Q", f"/DAppVersion={version}", "windows.iss", folder=folder)
        return folder / f"pyside-{version}-setup.exe"
    if MACOS:
        file = folder / f"pyside-{version}-macos.zip"
        run("ditto", "-c", "-k", "--keepParent", "dist/Pyside Memo.app", file, folder=folder)
        return file
    file = folder / f"pyside-{version}-linux.tar.gz"
    run("tar", "-czf", file, "-C", "dist", "Pyside Memo", folder=folder)
    return file


def electron(folder: Path, version: str) -> Path:
    package = {
        "name": "electron-memo", "productName": "Electron Memo", "version": version, "main": "main.js", "author": "AIGenEnv", "description": "test",
        "devDependencies": {"electron": "45.8.2", "electron-builder": "26.18.0"},
        "build": {
            "appId": "dev.example.electronmemo", "publish": None, "npmRebuild": False, "win": {"target": "nsis"},
            "nsis": {"oneClick": False, "perMachine": False, "deleteAppDataOnUninstall": False},
            "mac": {"target": "dmg", "identity": None}, "linux": {"target": "AppImage", "category": "Utility", "executableName": "electron-memo"},
        },
    }
    (folder / "package.json").write_text(json.dumps(package), encoding="utf-8")
    (folder / "main.js").write_text(ELECTRON, encoding="utf-8")
    npm, npx = (shutil.which(name) for name in ("npm", "npx"))
    run(npm, "install", "--no-audit", "--no-fund", folder=folder)
    run(npx, "electron-builder", "--publish", "never", folder=folder)
    pattern = {"win32": "*.exe", "darwin": "*.dmg"}.get(sys.platform, "*.AppImage")
    return next(file for file in (folder / "dist").glob(pattern) if version in file.name)


def attempt(*arguments) -> int:
    screen = [] if WINDOWS or MACOS else ["xvfb-run", "-a"]
    return subprocess.run([*screen, sys.executable, str(SCRIPT), *map(str, arguments)], check=False).returncode


def main(place: Path) -> int:
    results = []
    data = {
        "Pyside Memo": "~/pyside-memo-data",
        "Electron Memo": "%APPDATA%/electron-memo" if WINDOWS else "~/Library/Application Support/electron-memo" if MACOS else "~/.config/electron-memo",
    }
    for title, make in (("Pyside Memo", pyside), ("Electron Memo", electron)):
        folder = place / make.__name__
        folder.mkdir(parents=True)
        old, new = (make(folder, version) for version in VERSIONS)
        rest = ("--title", title, "--data", data[title])
        code = attempt(new, "--version", VERSIONS[1], "--previous", old, "--previous-version", VERSIONS[0], *rest)
        results.append((f"{title}: {new.suffix} installed, updated, started, removed", code == 0))
    # An app whose self-check passes and whose window never comes must not be published.
    broken = pyside(place / "pyside", "9.9.9")
    results.append(("an app that shows an error instead of its window is stopped", attempt(broken, "--title", "Pyside Memo", "--version", "9.9.9") == 1))
    text = "\n".join([f"## Installers on {sys.platform}", *(f"- {'OK' if good else '**FAIL**'} {name}" for name, good in results)]) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as file:
            file.write(text)
    return 0 if all(good for _, good in results) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(Path(sys.argv[1]).resolve()))
