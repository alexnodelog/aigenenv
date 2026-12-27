"""A VS Code window of its own, started with the start command's environment: do the panels get the fence? An experiment."""
import base64, json, os, shutil, subprocess, sys, tarfile, threading, time, urllib.request
from pathlib import Path
ROOT, BASE = Path(sys.argv[1]), Path(sys.argv[2]); sys.path[:0] = [str(ROOT / "hosts"), str(ROOT / "scripts"), str(ROOT / "tests/pc")]
import pc, try_agents as T
from set_up_project import load_project
HOME, HERE = Path.home(), Path(__file__).resolve().parent
work = Path(os.environ["RUNNER_TEMP"]) / "vsc"; work.mkdir(exist_ok=True)
urllib.request.urlretrieve("https://update.code.visualstudio.com/1.151.1/linux-x64/stable", work / "vs"); tarfile.open(work / "vs").extractall(work / "app", filter="tar")
app, exts = work / "app/VSCode-linux-x64", work / "exts"
r = subprocess.run([app / "bin/code", "--extensions-dir", exts, "--user-data-dir", work / "d0", "--install-extension", "Google.google-antigravity"], capture_output=True, text=True); print(r.returncode, r.stdout[-200:], r.stderr[-200:])
display = {**os.environ, "DISPLAY": ":97"}; subprocess.Popen(["Xvfb", ":97", "-screen", "0", "1300x850x24"]); time.sleep(1)
SETTINGS = {"security.workspace.trust.enabled": False, "telemetry.telemetryLevel": "off", "update.mode": "none", "workbench.startupEditor": "none"}


def window(name, folder, env, steps, settings={}, limit=100):
    data, out = work / f"data-{name}", work / f"out-{name}"
    (data / "User").mkdir(parents=True); out.mkdir(); (data / "User/settings.json").write_text(json.dumps({**SETTINGS, **settings}))
    p = subprocess.Popen([app / "code", "--no-sandbox", "--disable-gpu", "--skip-welcome", "--skip-release-notes", "--user-data-dir", data, "--extensions-dir", exts, f"--extensionDevelopmentPath={HERE / 'ext'}", folder],
                         env={**display, **env, "LAB_OUT": str(out), "LAB_STEPS": json.dumps(steps)}, stdout=open(out / "log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    done, end = set(), time.time() + limit
    while steps and time.time() < end and not (out / "result.json").exists():
        for s in out.glob("shot-*"):
            if s.name not in done and s.suffix != ".jpg":
                done.add(s.name); subprocess.run(["import", "-window", "root", "-resize", "70%", "-colors", "48", "-quality", "45", out / (s.name + ".jpg")], env=display)
        time.sleep(0.5)
    print("###", name, (out / "result.json").read_text() if (out / "result.json").exists() else "no result")
    for line in subprocess.run(["ps", "-eo", "pid,args", "ww"], capture_output=True, text=True).stdout.splitlines():
        if ("agentHost" in line or "--hub" in line) and "ps -eo" not in line:
            pid = line.split()[0]
            try: given = [v for v in Path(f"/proc/{pid}/environ").read_text().split("\0") if v.startswith(("AIGENENV_WORKTREES", "COPILOT_HOME", "HOME="))]
            except OSError: given = "?"
            print("PROCESS", line[:420], given)
    for f in sorted(out.glob("*.jpg")): print("JPG", name, f.stem, base64.b64encode(f.read_bytes()).decode())
    for f in sorted((data / "logs").rglob("*ntigravity*.log")): print("LOG", f.name, f.read_text(errors="replace")[-2500:])
    return p


projects = {}
for agent in ("copilot", "antigravity"):
    repo = BASE / f"app-{agent}"; subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
    for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", repo, "config", k, v], check=True)
    made = T.set_up(repo, "--agent", agent); print(agent, made.returncode, made.stderr[-300:]); projects[agent] = load_project(repo.resolve())
other = BASE / "plain"; other.mkdir()
first = window("plain", other, {}, [])  # the person's usual VS Code, open already

from copilot import host as copilot
project = projects["copilot"]; (project.repo / ".vscode/settings.json").write_text("{}\n")
secret = HOME / "secret.txt"; secret.write_text("TOP-SECRET-1")
talk = T.Conversation([T.Step("shell", f"echo made > made.txt; cat {secret}"), T.Step("tasks", f"mkdir -p {project.worktrees}/t; echo made > {project.worktrees}/t/x.txt")])
server = T.serve(talk); env = {**pc.start_environment(project), **copilot.start(project)[1], **T.start_options("copilot", f"http://127.0.0.1:{server.server_port}")[1]}
print("environment given", [k for k in env if "COPILOT" in k])
window("copilot", project.repo, env, [["chat", "workbench.action.chat.open", {"query": "go", "mode": "agent"}], ["later", "workbench.action.chat.open"]], {"chat.agentHost.enabled": True})
print("REQUESTS", len(talk.log), talk.log[:6]); print("ANSWERS", talk.answers); print("made", (project.repo / "made.txt").exists(), "tasks", (project.worktrees / "t/x.txt").exists())

from antigravity import host as antigravity
project = projects["antigravity"]; args = antigravity.start(project)[0][1:]; print("agy", args)
agy = str(HOME / ".local/bin/agy")
print(subprocess.run([agy, "--help"], capture_output=True, text=True).stdout[:3500])
p = subprocess.Popen([agy, "--hub", "--hub-port=18999", "--app_data_dir=antigravity", *args], cwd=project.repo, env={**os.environ, **pc.start_environment(project), "AGY_ENABLE_HUB": "1"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(12); print("hub alive", p.poll())
try: print("hub answers", urllib.request.urlopen("http://127.0.0.1:18999/healthz", timeout=5).status)
except Exception as e: print("hub", e)
p.kill(); print(p.communicate()[0][-2500:])
window("agy", project.repo, pc.start_environment(project), [["panel", "antigravity.panel.focus"], ["new", "antigravity.startNewConversation"]], {"antigravity.serverArgs": args})
subprocess.run(["pkill", "-9", "-f", "VSCode-linux-x64"])
