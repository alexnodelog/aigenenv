"""hosts/window.py with a real VS Code: does the window get the environment and the settings? An experiment."""
import base64, json, os, subprocess, sys, tarfile, time, urllib.request, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
ROOT, BASE = Path(sys.argv[1]), Path(sys.argv[2]); sys.path[:0] = [str(ROOT / "hosts"), str(ROOT / "scripts"), str(ROOT / "tests/pc")]
import pc, try_agents as T
from set_up_project import load_project
WIN, HERE = pc.WINDOWS, Path(__file__).resolve().parent
work = Path(os.environ["RUNNER_TEMP"]) / "vsc"; work.mkdir(exist_ok=True)
urllib.request.urlretrieve("https://update.code.visualstudio.com/1.151.1/" + ("win32-arm64-archive" if WIN else "linux-x64") + "/stable", work / "vs")
(zipfile.ZipFile(work / "vs").extractall(work / "app")) if WIN else tarfile.open(work / "vs").extractall(work / "app", filter="tar")
real = work / "app/bin/code.cmd" if WIN else work / "app/VSCode-linux-x64/bin/code"
exts = work / "exts"; subprocess.run([str(real), "--extensions-dir", str(exts), "--user-data-dir", str(work / "d0"), "--install-extension", "Google.google-antigravity"], capture_output=True)
extra = f'--disable-gpu --skip-welcome --skip-release-notes --disable-workspace-trust --extensions-dir "{exts}" "--extensionDevelopmentPath={HERE / "ext"}"'
bin = work / "bin"; bin.mkdir()
if WIN: (bin / "code.cmd").write_text(f'@call "{real}" {extra} %*\r\n')
else: (bin / "code").write_text(f'#!/bin/sh\nexec "{real}" --no-sandbox {extra} "$@"\n'); (bin / "code").chmod(0o755); subprocess.Popen(["Xvfb", ":97", "-screen", "0", "1300x850x24"]); os.environ["DISPLAY"] = ":97"; time.sleep(1)
os.environ["PATH"] = f"{bin}{os.pathsep}{os.environ['PATH']}"
for agent, steps in (("copilot", [["chat", "workbench.action.chat.open", {"query": "go", "mode": "agent"}], ["picker", "workbench.action.chat.openSessionTargetPicker"]]), ("antigravity", [["panel", "antigravity.panel.focus"]])):
    repo = BASE / f"app {agent}"; subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", str(repo), "config", k, v], check=True)
    made = T.set_up(repo, "--agent", agent); print("set up", agent, made.returncode, made.stderr[-300:]); project = load_project(repo.resolve())
    out = work / f"out-{agent}"; out.mkdir()
    r = subprocess.run([*T.UV, str(ROOT / "hosts/window.py"), str(repo)], env={**os.environ, "LAB_OUT": str(out), "LAB_STEPS": json.dumps(steps)}, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120); print("window", r.returncode, r.stdout[-300:], r.stderr[-600:])
    done, end = set(), time.time() + 100
    while time.time() < end and not (out / "result.json").exists():
        for s in out.glob("shot-*"):
            if s.name not in done and s.suffix != ".jpg" and not WIN: done.add(s.name); subprocess.run(["import", "-window", "root", "-resize", "70%", "-colors", "48", "-quality", "45", out / (s.name + ".jpg")])
        time.sleep(0.5)
    print("###", agent, (out / "result.json").read_text() if (out / "result.json").exists() else "no result")
    data = project.private / "vscode"; data = data if data.is_dir() else Path.home() / ".config/Code"; print("SETTINGS", (data / "User/settings.json").read_text()[:1500] if (data / "User/settings.json").is_file() else None)
    for f in data.rglob("*"):
        if f.is_file() and f.stat().st_size < 3e6 and f.name != "settings.json":
            
            try: f.read_bytes()
            except OSError: continue
            text = f.read_bytes().decode("utf-8", "replace")
            for word in ("allowUnsandboxedCommands", "andboxBySource", "COPILOT_HOME", ".worktrees"):
                if word in text: i = text.index(word); print("FOUND", word, f.relative_to(data), repr(text[max(0, i - 200):i + 700]))
    if WIN: lines = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | % { $_.CommandLine }"], capture_output=True, text=True, errors="replace").stdout.splitlines()
    else: lines = subprocess.run(["ps", "-eo", "args", "ww"], capture_output=True, text=True).stdout.splitlines()
    for line in lines:
        if "--hub" in line or "agentHost" in line: print("PROCESS", line[:500])
    for f in sorted(out.glob("*.jpg")): print("JPG", agent, f.stem, base64.b64encode(f.read_bytes()).decode())
