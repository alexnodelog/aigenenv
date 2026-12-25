"""The desktop icon that starts a project's coding agent."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pc

START = Path(__file__).with_name("start.py")


def desktop() -> Path:
    if not pc.WINDOWS and not pc.MACOS and shutil.which("xdg-user-dir"):
        found = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, check=False).stdout.strip()
        if found:
            return Path(found)
    return pc.HOME / "Desktop"


def make(project: pc.Project) -> Path:
    return (make_windows if pc.WINDOWS else make_macos if pc.MACOS else make_linux)(project)


def make_windows(project: pc.Project) -> Path:
    # The values go in as environment variables, so no character of a path is read as PowerShell.
    code = (
        "$folder = [Environment]::GetFolderPath('Desktop');"
        "$file = Join-Path $folder ($env:AIGENENV_NAME + '.lnk');"
        "$link = (New-Object -ComObject WScript.Shell).CreateShortcut($file);"
        "$link.TargetPath = $env:AIGENENV_PYTHON;"
        "$link.Arguments = '\"' + $env:AIGENENV_START + '\" \"' + $env:AIGENENV_REPO + '\"';"
        "$link.WorkingDirectory = $env:AIGENENV_REPO;"
        "$link.Save();"
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $file"
    )
    values = {"AIGENENV_NAME": project.repo.name, "AIGENENV_PYTHON": sys.executable,
              "AIGENENV_START": str(START), "AIGENENV_REPO": str(project.repo)}
    powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    result = subprocess.run([str(powershell), "-NoProfile", "-Command", code], env={**os.environ, **values},
                            capture_output=True, text=True, encoding="utf-8", check=False)
    if result.returncode != 0:
        raise pc.SetupError(f"바로가기를 만들지 못했습니다.\n{result.stderr.strip()}")
    return Path(result.stdout.strip())


def make_linux(project: pc.Project) -> Path:
    def quote(value: object) -> str:
        text = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`")
        return '"' + text.replace("%", "%%") + '"'

    folder = desktop() if desktop().is_dir() else pc.HOME / ".local" / "share" / "applications"
    file = folder / f"aigenenv-{project.repo.name}.desktop"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("\n".join([
        "[Desktop Entry]", "Type=Application", f"Name={project.repo.name}", "Terminal=true",
        f"Exec={quote(sys.executable)} {quote(START)} {quote(project.repo)}", "",
    ]), encoding="utf-8")
    file.chmod(0o755)
    return file


def make_macos(project: pc.Project) -> Path:
    def quote(value: object) -> str:
        return "'" + str(value).replace("'", "'\\''") + "'"

    file = desktop() / f"{project.repo.name}.command"
    file.write_text(f"#!/bin/sh\nexec {quote(sys.executable)} {quote(START)} {quote(project.repo)}\n", encoding="utf-8")
    file.chmod(0o755)
    return file
