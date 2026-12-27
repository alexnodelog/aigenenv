"""OpenCode in VS Code: is what an extension starts inside the fence? An experiment."""
import base64, json, os, re, subprocess, sys, tarfile, time, urllib.request
from pathlib import Path
ROOT, BASE = Path(sys.argv[1]), Path(sys.argv[2]); sys.path[:0] = [str(ROOT / "hosts"), str(ROOT / "scripts"), str(ROOT / "tests/pc")]
import try_agents as T
HOME, HERE = Path.home(), Path(__file__).resolve().parent
work = Path(os.environ["RUNNER_TEMP"]) / "vsc"; work.mkdir(exist_ok=True)
repo = BASE / "app"; subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", repo, "config", k, v], check=True)
print("set up", T.set_up(repo, "--agent", "opencode", "--archetype", "pc-app-python").returncode)
secret = HOME / "secret.txt"; secret.write_text("TOP-SECRET-1")


def steps():
    return [*T.steps_for(repo), T.Step("read a secret", f"cat {secret}", expect=r"No such file|denied|not permitted"), T.Step("write outside", f"echo x > {HOME}/leak.txt", expect=r"Read-only|denied|not permitted|No such")]


def drive(name, talk):
    """Through the background server the extension started: `opencode run` alone uses the same one."""
    try: r = subprocess.run(["opencode", "run", "--model", "test/test", "go"], cwd=repo, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240); print(name, "exit", r.returncode, r.stdout[-300:], r.stderr[-1200:])
    except subprocess.TimeoutExpired as e: print(name, "no end", e.stdout, e.stderr)
    for step, wrong in T.judge(talk): print("RESULT", name, "|", step, "|", "OK" if not wrong else "WRONG " + wrong[:400])
    print("leak", (HOME / "leak.txt").exists()); (HOME / "leak.txt").unlink(missing_ok=True)


# 2. The two extensions in a usual VS Code window.
urllib.request.urlretrieve("https://update.code.visualstudio.com/1.151.1/linux-x64/stable", work / "vs"); tarfile.open(work / "vs").extractall(work / "app", filter="tar")
app, exts = work / "app/VSCode-linux-x64", work / "exts"
for e in ("koltyakov.varro", "sst-dev.opencode"):
    r = subprocess.run([app / "bin/code", "--extensions-dir", exts, "--user-data-dir", work / "d0", "--install-extension", e], capture_output=True, text=True); print(e, r.returncode, r.stdout[-150:], r.stderr[-150:])
for f in exts.glob("*/package.json"):
    c = json.loads(f.read_text()).get("contributes", {}); print("EXT", f.parent.name, [x["command"] for x in c.get("commands", [])], json.dumps(c.get("views", {}))[:500]); conf = c.get("configuration", {})
    for part in conf if isinstance(conf, list) else [conf]: print("CONF", json.dumps({k: {n: v.get(n) for n in ("default", "enum", "scope", "enumDescriptions", "description", "markdownDescription")} for k, v in part.get("properties", {}).items() if k.startswith(("varro.permissions", "varro.server"))}))
display = {**os.environ, "DISPLAY": ":97"}; subprocess.Popen(["Xvfb", ":97", "-screen", "0", "1300x850x24"]); time.sleep(1)


def window(name, want):
    talk = T.Conversation(steps()); model = T.start_options("opencode", f"http://127.0.0.1:{T.serve(talk).server_port}")[1]
    data, out = work / f"data-{name}", work / f"out-{name}"; (data / "User").mkdir(parents=True); out.mkdir()
    (data / "User/settings.json").write_text(json.dumps({"security.workspace.trust.enabled": False, "telemetry.telemetryLevel": "off", "update.mode": "none", "workbench.startupEditor": "none"}))
    p = subprocess.Popen([app / "code", "--no-sandbox", "--disable-gpu", "--skip-welcome", "--skip-release-notes", "--user-data-dir", data, "--extensions-dir", exts, f"--extensionDevelopmentPath={HERE / 'ext'}", repo],
                         env={**display, **model, "LAB_OUT": str(out), "LAB_STEPS": json.dumps(want)}, stdout=open(out / "log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    done, end = set(), time.time() + 90
    while time.time() < end and not (out / "result.json").exists():
        for s in out.glob("shot-*"):
            if s.name not in done and s.suffix != ".jpg": done.add(s.name); subprocess.run(["import", "-window", "root", "-resize", "70%", "-colors", "48", "-quality", "45", out / (s.name + ".jpg")], env=display)
        time.sleep(0.5)
    print("###", name, (out / "result.json").read_text() if (out / "result.json").exists() else "no result")
    for line in subprocess.run(["ps", "-eo", "pid,args", "ww"], capture_output=True, text=True).stdout.splitlines():
        pid, _, args = line.strip().partition(" ")
        if "opencode" not in args or "ps -eo" in args or "extensions-dir" in args or "oc.py" in args: continue
        given = dict(v.split("=", 1) for v in subprocess.run(["sudo", "cat", f"/proc/{pid}/environ"], capture_output=True, text=True).stdout.split("\0") if v.startswith("OPENCODE") and "=" in v); cwd = subprocess.run(["sudo", "readlink", f"/proc/{pid}/cwd"], capture_output=True, text=True).stdout.strip()
        print("PROCESS", pid, args[:300], cwd, sorted(given))
        ports = re.findall(r"127\.0\.0\.1:(\d+)\s.*pid=%s," % pid, subprocess.run(["sudo", "ss", "-ltnp"], capture_output=True, text=True).stdout)
        print("ports", ports)
    services = lambda: subprocess.run(["pgrep", "-fa", "serve --service"], capture_output=True, text=True).stdout
    print("SERVICES before", services()); drive(name, talk); print("SERVICES after", services())
    for f in sorted(out.glob("*.jpg")): print("JPG", name, f.stem, base64.b64encode(f.read_bytes()).decode())
    for f in (data / "logs").rglob("*arro*.log"): print("LOG", f.name, f.read_text(errors="replace")[-2500:])
    os.killpg(p.pid, 9); subprocess.run(["opencode", "service", "stop"], capture_output=True)


subprocess.run(["opencode", "service", "stop"], capture_output=True)
views = json.loads(next(exts.glob("koltyakov.varro*/package.json")).read_text())["contributes"].get("views", {}); first = next(v["id"] for group in views.values() for v in group)
for name, want in (("varro", [["panel", first + ".focus"], ["later", "varro.chat.newSession"]]), ("terminal", [["terminal", "opencode.openTerminal"]])):
    try: window(name, want)
    except Exception: import traceback; traceback.print_exc()
