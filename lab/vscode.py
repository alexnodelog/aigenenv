"""Experiment: does a VS Code window get the environment of the command that opened it, also when VS Code is open already?"""
import os, shutil, subprocess, sys, time, tarfile, zipfile, urllib.request
from pathlib import Path
base = Path(os.environ["RUNNER_TEMP"]) / "vsc"; base.mkdir(exist_ok=True); WIN, MAC = sys.platform == "win32", sys.platform == "darwin"
kind = "win32-x64-archive" if WIN else "darwin-universal" if MAC else "linux-x64"
got = base / "vs.bin"; urllib.request.urlretrieve(f"https://update.code.visualstudio.com/latest/{kind}/stable", got); app = base / "app"
if WIN: zipfile.ZipFile(got).extractall(app); code = app / "bin/code.cmd"
elif MAC: subprocess.run(["unzip", "-q", str(got), "-d", str(app)], check=True); code = app / "Visual Studio Code.app/Contents/Resources/app/bin/code"
else: tarfile.open(got).extractall(app, filter="tar"); code = app / "VSCode-linux-x64/bin/code"
exts = base / "exts"; shutil.copytree(Path(__file__).with_name("ext"), exts / "lab.envlab-1.0.0")
data = base / "data"; (data / "User").mkdir(parents=True); (data / "User/settings.json").write_text('{"security.workspace.trust.enabled": false, "telemetry.telemetryLevel": "off", "update.mode": "none"}')
common = ["--user-data-dir", str(data), "--extensions-dir", str(exts), "--skip-welcome", "--skip-release-notes", "--disable-gpu"]
def open_(name, env, *more):
    folder = base / name; folder.mkdir(exist_ok=True); (folder / "env.json").unlink(missing_ok=True)
    done = subprocess.run([str(code), *common, *more, str(folder)], env={**os.environ, **env}, capture_output=True, text=True, timeout=100, shell=False)
    for _ in range(60):
        if (folder / "env.json").exists(): time.sleep(1); break
        time.sleep(1)
    print(name, more, done.returncode, done.stderr[-200:], (folder / "env.json").read_text() if (folder / "env.json").exists() else "NO WINDOW", flush=True)
print(subprocess.run([str(code), "--version"], capture_output=True, text=True).stdout)
own = {"COPILOT_HOME": "/x/copilot", "UV_CACHE_DIR": "/x/uv", "AIGENENV_WORKTREES": "/x/w"}
open_("a-first-no-env", {})
open_("b-then-env", own, "--new-window")
open_("c-then-no-env", {}, "--new-window")
open_("b-then-env", {**own, "COPILOT_HOME": "/x/other"})
os._exit(0)
