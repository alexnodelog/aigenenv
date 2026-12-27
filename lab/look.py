"""Experiment: does chat.disableAIFeatures in a project's .vscode/settings.json take away VS Code's own chat, and leave Claude Code's and Codex's panels?"""
import json, os, shutil, subprocess, tarfile, time, urllib.request
from pathlib import Path
base = Path(os.environ["RUNNER_TEMP"]) / "vsc"; base.mkdir(); shots = base / "shots"; shots.mkdir()
urllib.request.urlretrieve("https://update.code.visualstudio.com/1.151.1/linux-x64/stable", base / "vs"); tarfile.open(base / "vs").extractall(base / "app", filter="tar")
code = base / "app/VSCode-linux-x64/bin/code"; exts = base / "exts"
for name in ("anthropic.claude-code", "openai.chatgpt"):
    r = subprocess.run([code, "--extensions-dir", exts, "--user-data-dir", base / "d0", "--install-extension", name], capture_output=True, text=True); print(name, r.returncode, r.stdout[-200:], r.stderr[-300:])
shutil.copytree(Path(__file__).with_name("ext"), exts / "lab.look-1.0.0")
for name, trust in (("without", False), ("with", False), ("with-untrusted", True)):
    data, folder = base / f"data-{name}", base / name
    (data / "User").mkdir(parents=True); (folder / ".vscode").mkdir(parents=True)
    (data / "User/settings.json").write_text(json.dumps({"security.workspace.trust.enabled": trust, "security.workspace.trust.startupPrompt": "never", "telemetry.telemetryLevel": "off", "update.mode": "none", "extensions.supportUntrustedWorkspaces": {"lab.look": {"supported": True}}}))
    if name != "without": (folder / ".vscode/settings.json").write_text('{"chat.disableAIFeatures": true}')
    p = subprocess.Popen([base / "app/VSCode-linux-x64/code", "--no-sandbox", "--disable-gpu", "--skip-welcome", "--skip-release-notes", "--user-data-dir", data, "--extensions-dir", exts, folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    done = set(); end = time.time() + 120
    while time.time() < end and not (folder / "result.json").exists():
        for s in folder.glob("shot-*"):
            if s.name not in done: done.add(s.name); subprocess.run(["import", "-window", "root", shots / f"{name}-{s.name[5:]}.png"])
        time.sleep(0.5)
    print("###", name, (folder / "result.json").read_text() if (folder / "result.json").exists() else "NO RESULT", flush=True)
    os.killpg(p.pid, 9); time.sleep(2)
