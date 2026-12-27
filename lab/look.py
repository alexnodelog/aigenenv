"""Experiment: does chat.disableAIFeatures in a project's .vscode/settings.json take away VS Code's own chat, and leave Claude Code's and Codex's panels?"""
import json, os, shutil, subprocess, tarfile, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
base = Path(os.environ["RUNNER_TEMP"]) / "vsc"; base.mkdir(); shots = base / "shots"; shots.mkdir()
urllib.request.urlretrieve("https://update.code.visualstudio.com/1.151.1/linux-x64/stable", base / "vs"); tarfile.open(base / "vs").extractall(base / "app", filter="tar")
code = base / "app/VSCode-linux-x64/bin/code"; exts = base / "exts"
for name in ():
    r = subprocess.run([code, "--extensions-dir", exts, "--user-data-dir", base / "d0", "--install-extension", name], capture_output=True, text=True); print(name, r.returncode, r.stdout[-200:], r.stderr[-300:])
ours = Path(__file__).with_name("ext").resolve()
def one(name, trust):
    data, folder = base / f"data-{name}", base / name
    (data / "User").mkdir(parents=True); (folder / ".vscode").mkdir(parents=True)
    (data / "User/settings.json").write_text(json.dumps({"security.workspace.trust.enabled": trust, "security.workspace.trust.startupPrompt": "never", "telemetry.telemetryLevel": "off", "update.mode": "none", "extensions.supportUntrustedWorkspaces": {"lab.look": {"supported": True}}}))
    pass
    log = open(shots / f"{name}.log", "w")
    display = f":{90 + len(name)}"
    x = subprocess.Popen(["Xvfb", display, "-screen", "0", "1400x900x24"]); time.sleep(1); env = {**os.environ, "DISPLAY": display}
    p = subprocess.Popen([base / "app/VSCode-linux-x64/code", "--no-sandbox", "--disable-gpu", "--skip-welcome", "--skip-release-notes", "--user-data-dir", data, "--extensions-dir", exts, f"--extensionDevelopmentPath={ours}", folder], stdout=log, stderr=log, env=env, start_new_session=True)
    done = set(); end = time.time() + 100
    shot = lambda n: subprocess.run(["import", "-window", "root", shots / f"{name}-{n}.png"], env=env)
    while time.time() < end and not (folder / "result.json").exists():
        for s in folder.glob("shot-*"):
            if s.name not in done: done.add(s.name); shot(s.name[5:])
        time.sleep(0.5)
    if not done: shot("end")
    os.killpg(p.pid, 9); x.kill()
    return name, (folder / "result.json").read_text() if (folder / "result.json").exists() else "NO RESULT"
import base64
def show(name):
    print("###", *one(name, False), flush=True)
    for n in ("chat", "picker"):
        f = shots / f"{name}-{n}.png"
        if f.exists():
            subprocess.run(["convert", f, "-crop", "620x900+780+0", "-resize", "85%", "-colors", "32", "-quality", "40", f.with_suffix(".jpg")])
            print(f"JPG {name}-{n} {base64.b64encode(f.with_suffix('.jpg').read_bytes()).decode()}", flush=True)
show("without")
root = Path(__file__).resolve().parents[1]
subprocess.run(["sudo", "mkdir", "-p", "/etc/github-copilot"], check=True)
subprocess.run(["sudo", "install", "-m", "644", root / "hosts/only_projects/copilot-settings.json", "/etc/github-copilot/managed-settings.json"], check=True)
show("managed")
