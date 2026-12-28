"""The desktop icons: one for each project, which opens it with its coding agent, and one for the menu."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pc

OPEN = Path(__file__).with_name("open_project.py")
MENU = Path(__file__).with_name("menu.py")


def desktop() -> Path:
    if not pc.WINDOWS and not pc.MACOS and shutil.which("xdg-user-dir"):
        found = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, check=False).stdout.strip()
        if found:
            return Path(found)
    return pc.HOME / "Desktop"


def make(project: pc.Project) -> Path:
    return make_link(project.repo.name, OPEN, [str(project.repo)])


def make_menu() -> Path:
    return make_link("AIGenEnv", MENU, [])


def make_link(name: str, script: Path, arguments: list[str]) -> Path:
    """An icon that runs one of our scripts in a window of its own."""
    return (make_windows if pc.WINDOWS else make_macos if pc.MACOS else make_linux)(name, [str(script), *arguments])


def make_windows(name: str, words: list[str]) -> Path:
    # The values go in as environment variables, so no character of a path is read as PowerShell.
    code = (
        "$folder = [Environment]::GetFolderPath('Desktop');"
        "$file = Join-Path $folder ($env:AIGENENV_NAME + '.lnk');"
        "$link = (New-Object -ComObject WScript.Shell).CreateShortcut($file);"
        "$link.TargetPath = $env:AIGENENV_PYTHON;"
        "$link.Arguments = $env:AIGENENV_WORDS;"
        "$link.WorkingDirectory = $env:AIGENENV_FOLDER;"
        "$link.Save();"
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $file"
    )
    # The last word is the folder of the project, or the script itself.
    folder = Path(words[-1]) if len(words) > 1 else Path(words[0]).parent
    values = {"AIGENENV_NAME": name, "AIGENENV_PYTHON": sys.executable,
              "AIGENENV_WORDS": " ".join(f'"{word}"' for word in words), "AIGENENV_FOLDER": str(folder)}
    powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    result = subprocess.run([str(powershell), "-NoProfile", "-Command", code], env={**os.environ, **values},
                            capture_output=True, text=True, encoding="utf-8", check=False)
    if result.returncode != 0:
        raise pc.SetupError(f"바로가기를 만들지 못했습니다.\n{result.stderr.strip()}")
    return Path(result.stdout.strip())


def make_linux(name: str, words: list[str]) -> Path:
    def quote(value: object) -> str:
        text = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`")
        return '"' + text.replace("%", "%%") + '"'

    folder = desktop() if desktop().is_dir() else pc.HOME / ".local" / "share" / "applications"
    file = folder / f"aigenenv-{name}.desktop"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("\n".join([
        "[Desktop Entry]", "Type=Application", f"Name={name}", "Terminal=true",
        f"Exec={' '.join(map(quote, [sys.executable, *words]))}", "",
    ]), encoding="utf-8")
    file.chmod(0o755)
    return file


def make_macos(name: str, words: list[str]) -> Path:
    def quote(value: object) -> str:
        return "'" + str(value).replace("'", "'\\''") + "'"

    file = desktop() / f"{name}.command"
    file.write_text(f"#!/bin/sh\nexec {' '.join(map(quote, [sys.executable, *words]))}\n", encoding="utf-8")
    file.chmod(0o755)
    return file
