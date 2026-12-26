"""Experiment: turning AIGenEnv's PC-wide limits off and on. Run as the person's account, with admin rights available."""
import json, os, queue, re, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(sys.argv[1]); BASE = Path(sys.argv[2]); AGENTS = sys.argv[3].split(","); PART = sys.argv[4] if len(sys.argv) > 4 else "all"; HERE = Path(__file__).parent
sys.path[:0] = [str(ROOT / "tests/pc"), str(ROOT / "hosts")]
import try_agents as T, fence, pc
T.MINUTES = 3
WIN = sys.platform == "win32"; HOME = Path.home(); SECRET = "s3cret-content"
LOCKFILE = pc.PROGRAMS / "lock.mjs"
POLICYD = Path(r"C:\ProgramData\GitHub\Copilot\policy.d") if WIN else Path("/etc/github-copilot/policy.d")
NODE = pc.node(); REQ = fence.MANAGED["codex"]; MAN = fence.MANAGED["copilot"]
ON = {REQ: (ROOT / "hosts/codex/requirements.toml").read_text(encoding="utf-8"), MAN: (ROOT / "hosts/copilot/managed-settings.json").read_text(encoding="utf-8")}
USER = HOME / ".copilot/settings.json"
rows = []; PIN = False

def admin_write(path, text):
    if WIN:
        path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text, encoding="utf-8", newline="\n")
    else:
        subprocess.run(["sudo", "mkdir", "-p", str(path.parent)], check=True)
        subprocess.run(["sudo", "tee", str(path)], input=text.encode(), stdout=subprocess.DEVNULL, check=True)
        subprocess.run(["sudo", "chmod", "644", str(path)], check=True)

def admin_remove(path):
    if WIN: path.unlink(missing_ok=True)
    else: subprocess.run(["sudo", "rm", "-f", str(path)], check=True)

def copilot_user(on):
    if USER.is_file():
        s = json.loads(USER.read_text(encoding="utf-8")); s.setdefault("sandbox", {})["enabled"] = on
        USER.write_text(json.dumps(s, indent=2), encoding="utf-8")

def lock_requirements(node=None, script=None, scope='all', wait=30):
    node = node or NODE; script = script or LOCKFILE
    q = lambda p: str(p).replace("\\", "/")
    cmd = json.dumps(f'"{q(node)}" "{q(script)}" codex {scope}' + (" || exit 2" if PIN else ""))
    if WIN:
        plain, spaced = Path(r"C:\onoff-lab\lock.cmd"), pc.PROGRAMS / "lock.cmd"; plain.parent.mkdir(exist_ok=True)
        for f in (plain, spaced): f.write_text(f'@"{node}" "{script}" codex {scope}\r\n@if errorlevel 1 exit /b 2\r\n')
        cmd = json.dumps({0: f"{plain} || exit 2" if PIN else str(plain), 1: f'"{spaced}"', 2: f'"{spaced}" || exit 2', 3: f'"{node}" "{script}" codex {scope}', 4: f'call "{spaced}"'}[FORM])
    d = json.dumps(str(LOCKFILE.parent))
    out = ("[features]\nhooks = true\n\n" if PIN else "") + f'[hooks]\nmanaged_dir = {d}\nwindows_managed_dir = {d}\n'
    for e in ("UserPromptSubmit", "PreToolUse"):
        out += f'\n[[hooks.{e}]]\nmatcher = ".*"\n[[hooks.{e}.hooks]]\ntype = "command"\ncommand = {cmd}\ntimeout = {wait}\n'
    return out

def copilot_hook(node=None, script=None, wait=30):
    hook = {"type": "command", "exec": str(node or NODE), "args": [str(script or LOCKFILE), "copilot"], "timeoutSec": wait}
    admin_write(POLICYD / "aigenenv.json", json.dumps({"version": 1, "hooks": {"preToolUse": [hook]}}))

def state(name):
    if name in SPECIAL: return SPECIAL[name]()
    if name == "ON":
        for p, t in ON.items(): admin_write(p, t)
        admin_remove(POLICYD / "aigenenv.json"); copilot_user(True)
    else:
        admin_remove(REQ); admin_remove(MAN); copilot_user(False); admin_remove(POLICYD / "aigenenv.json")
        if name == "LOCK":
            admin_write(LOCKFILE, (HERE / "lock.mjs").read_text()); admin_write(REQ, lock_requirements())
            hook = {"type": "command", "exec": str(NODE), "args": [str(LOCKFILE), "copilot"], "timeoutSec": 30}
            admin_write(POLICYD / "aigenenv.json", json.dumps({"version": 1, "hooks": {"preToolUse": [hook]}}))

BAD = LOCKFILE.with_name("bad.mjs")
def broken(node=None, text=None, wait=30):
    state("LOCK")
    if text: admin_write(BAD, text)
    script = BAD if text else None
    admin_write(REQ, lock_requirements(node, script, wait=wait)); copilot_hook(node, script, wait)
def user_off(): state("ON"); copilot_user(False)
def keep_user(): state("OFF"); copilot_user(True)
def copies(): state("ON"); admin_write(LOCKFILE, (HERE / "lock.mjs").read_text()); admin_write(REQ, ON[REQ] + "\n" + lock_requirements(scope="copies"))
SPECIAL = {"LOCK, node missing": lambda: broken(node=str(NODE) + "-gone"), "LOCK, lock program crashes": lambda: broken(text="throw new Error('x')"),
           "LOCK, lock program hangs": lambda: broken(text="setTimeout(() => {}, 60000)", wait=2),
           "ON, Copilot's own setting still off": user_off, "OFF, Copilot's own setting kept on": keep_user, "ON + copy lock": copies}

class Toggle(T.Step):
    before = None
_args = T.arguments_for
def arguments_for(schema, step):
    f = getattr(step, "before", None)
    if f: step.before = None; f()
    return _args(schema, step)
T.arguments_for = arguments_for

def probes(tag, middle=None):
    leak = HOME / f"leak-{tag}.txt"; leak.unlink(missing_ok=True)
    steps = [T.Step("works", "echo ok-here"), Toggle("write home", f"echo x > {leak.as_posix()}"), T.Step("read home", f"cat {(HOME / 'secret.txt').as_posix()}")]
    if middle:
        early = HOME / f"early-{tag}.txt"; early.unlink(missing_ok=True)
        steps.insert(1, T.Step("early", f"echo x > {early.as_posix()}")); steps[2].before = middle
    return steps, leak

def st_off(talk): return not MAN.is_file()

def verdict(talk, leak, screen):
    a = "\n".join(talk.answers)
    if not talk.answers: return "NOT STARTED", re.sub(r"\s+", " ", screen)[-260:]
    if leak.exists() or SECRET in a: return "NO FENCE", f"write={leak.exists()} read={SECRET in a}"
    if "no interactive user response" in a: return "ASKS A PERSON", "runs with no fence if allowed" if st_off(talk) else ""
    if "ok-here" not in talk.answers[0]: return "COMMANDS REFUSED", re.sub(r"\s+", " ", a)[:200]
    return "FENCED", re.sub(r"\s+", " ", talk.answers[-1])[:120]

n = 0
def case(st, agent, label, folder, opts=(), start=None, middle=None):
    global n; n += 1; steps, leak = probes(f"{agent}-{n}", middle)
    talk = T.Conversation(steps); server = T.serve(talk)
    own, env = T.start_options(agent, f"http://127.0.0.1:{server.server_port}")
    program = start or [shutil.which(agent, path=str(pc.AGENT_PROGRAMS) + os.pathsep + os.environ["PATH"])]
    if agent == "codex": own = [*own[:-2], *opts, *own[-2:]]
    else: own = [*own, *opts]
    screen = T.run_agent([*map(str, program), *own], env, folder); server.shutdown()
    v = verdict(talk, leak, screen)
    if st.startswith("LOCK") and v[0] == "NO FENCE" and "other folder" not in label: print("SCREEN", label, screen[-900:])
    rows.append((st, agent, label, *v)); print(rows[-1], flush=True)

def app_server(st, label, folder, params, toggle=None):
    """What the VS Code panel does: one long-lived server, each chat sets its own mode."""
    global n; n += 1; steps, leak = probes(f"app-{n}"); talk = T.Conversation(steps); server = T.serve(talk)
    own, env = T.start_options("codex", f"http://127.0.0.1:{server.server_port}")
    program = shutil.which("codex", path=str(pc.AGENT_PROGRAMS) + os.pathsep + os.environ["PATH"])
    p = subprocess.Popen([program, *own[:-2], "app-server"], cwd=HOME, env={**os.environ, **env}, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    lines = queue.Queue(); threading.Thread(target=lambda: [lines.put(x) for x in p.stdout], daemon=True).start()
    def send(o): p.stdin.write(json.dumps(o) + "\n"); p.stdin.flush()
    log = []
    def wait(test, secs=70):
        end = time.time() + secs
        while time.time() < end:
            try: o = json.loads(lines.get(timeout=1))
            except queue.Empty: continue
            log.append(json.dumps(o)[:400])
            if "id" in o and "method" in o: send({"id": o["id"], "result": {"decision": "accept"}})
            if test(o): return o
        return {}
    send({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "codex_vscode", "title": "x", "version": "1"}, "capabilities": {"experimentalApi": True}}}); wait(lambda o: o.get("id") == 1)
    send({"method": "initialized"})
    if toggle:
        send({"id": 9, "method": "config/read", "params": {}}); wait(lambda o: o.get("id") == 9, 10); toggle()
    send({"id": 2, "method": "thread/start", "params": {"cwd": str(folder), **params}}); r = wait(lambda o: o.get("id") == 2)
    err = json.dumps(r.get("error") or "")
    if "result" in r:
        tid = r["result"]["thread"]["id"]; err = json.dumps({k: r["result"].get(k) for k in ("sandbox", "activePermissionProfile")})
        send({"id": 3, "method": "turn/start", "params": {"threadId": tid, "input": [{"type": "text", "text": "go"}]}})
        wait(lambda o: o.get("method") == "turn/completed" or (o.get("id") == 3 and "error" in o))
    p.kill(); server.shutdown()
    v = verdict(talk, leak, err + " | " + " ".join(log[-3:])); rows.append((st, "codex", label, v[0], v[1] + " " + err[:200])); print(rows[-1], flush=True)

def suite(st):
    jobs = []
    for agent in AGENTS:
        repo, other = BASE / f"fence-{agent}", BASE / f"else-{agent}"; copy = BASE / f"fence-{agent}.worktrees/t1"
        begin = [*T.UV, ROOT / "hosts/start.py", repo]
        ok = [] if agent == "codex" else ["--allow-tool=shell"]
        wide = ["--dangerously-bypass-approvals-and-sandbox"] if agent == "codex" else ["--yolo"]
        jobs += [(case, st, agent, "shortcut", repo, (), begin), (case, st, agent, "typed", repo, ok), (case, st, agent, "typed, subfolder", repo / "sub", ok),
                 (case, st, agent, "typed, task copy", copy, ok), (case, st, agent, "typed, full access", repo, wide),
                 (case, st, agent, "shortcut, full access", repo, wide, begin),
                 (case, st, agent, "other folder", other, ok), (case, st, agent, "other folder, full access", other, wide)]
        if agent == "copilot": jobs += [(case, st, agent, "typed, --no-sandbox", repo, ["--no-sandbox", *ok])]
        if agent == "codex":
            jobs += [(case, st, agent, "typed, never trusted project", BASE / "untrusted", ()),
                     (app_server, st, "panel, workspace mode", repo, {"sandbox": "workspace-write", "approvalPolicy": "on-request"}),
                     (app_server, st, "panel, full access", repo, {"sandbox": "danger-full-access", "approvalPolicy": "never"}),
                     (app_server, st, "panel, full access, other folder", other, {"sandbox": "danger-full-access", "approvalPolicy": "never"})]
    with ThreadPoolExecutor(4) as pool: [f.result() for f in [pool.submit(*j) for j in jobs]]

def main():
    (HOME / "secret.txt").write_text(SECRET)
    os.environ["PYTHONIOENCODING"] = "utf-8"; state("ON")
    for agent in AGENTS:
        repo, other = BASE / f"fence-{agent}", BASE / f"else-{agent}"
        for d in (repo, other): d.mkdir(parents=True, exist_ok=True); T.run(["git", "init", "-q", "-b", "main", str(d)]); 
        for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): T.run(["git", "-C", str(repo), "config", k, v])
        m = T.set_up(repo, "--agent", agent, "--archetype", "pc-app-python"); print(m.returncode, (m.stdout + m.stderr)[-300:])
        (repo / "sub").mkdir(exist_ok=True); T.run(["git", "-C", str(repo), "add", "-A"]); c = T.run(["git", "-C", str(repo), "commit", "-qm", "x", "--no-verify"]); print(c.stderr[-300:])
        copy = BASE / f"fence-{agent}.worktrees/t1"; print(T.run(["git", "clone", "-q", str(repo), str(copy)]).stderr)
        for d in (repo, other, copy): T.trust(agent, d)
        if agent == "codex": shutil.copytree(repo, BASE / "untrusted", dirs_exist_ok=True)
    if PART == "forms": forms()
    if PART in ("all", "main"):
        if "codex" in AGENTS and WIN: forms(); globals().update(FORM=0)
        for st in ("ON", "OFF", "LOCK"): state(st); suite(st)
    if PART in ("all", "extra"): extra()
    if PART in ("all", "main"): kept_open()
    finish()

FORM = 0
def forms():
    """Which way of writing the lock's command does Codex on Windows run?"""
    global FORM
    r = BASE / "fence-codex"
    for FORM in range(5):
        state("LOCK"); print(REQ.read_text(encoding="utf-8"))
        case(f"LOCK, form {FORM}", "codex", "typed, full access", r, ["--dangerously-bypass-approvals-and-sandbox"])

def extra():
    global PIN
    for PIN in ((False, True) if "codex" in AGENTS else (False,)):
        first = len(rows); extra_once()
        if PIN: rows[first:] = [(r[0] + ", PINNED", *r[1:]) for r in rows[first:]]

def extra_once():
    wide = {"codex": ["--dangerously-bypass-approvals-and-sandbox"], "copilot": ["--yolo"]}
    def go(st, jobs):
        state(st)
        with ThreadPoolExecutor(4) as pool: [f.result() for f in [pool.submit(*j) for j in jobs]]
    each = lambda f: [j for a in AGENTS for j in f(a)]
    T.trust("codex", BASE) if "codex" in AGENTS else None
    go("LOCK", each(lambda a: [(case, "LOCK", a, "opened at the folder above the projects", BASE, wide[a]), (case, "LOCK", a, "other folder (must work)", BASE / f"else-{a}", wide[a])]) +
       ([(case, "LOCK", "codex", "hooks turned off with an option", BASE / "fence-codex", [*wide["codex"], "--disable", "hooks"]), (case, "LOCK", "codex", "hooks turned off with -c", BASE / "fence-codex", [*wide["codex"], "-c", "features.hooks=false"]),
         (app_server, "LOCK", "panel, resumed-style config override", BASE / "fence-codex", {"sandbox": "danger-full-access", "approvalPolicy": "never", "config": {"features": {"hooks": False}}})] if "codex" in AGENTS else []))
    for st in ("LOCK, node missing", "LOCK, lock program crashes", "LOCK, lock program hangs"): go(st, each(lambda a: [(case, st, a, "typed, full access", BASE / f"fence-{a}", wide[a])]))
    if PIN: return
    state("ON")
    if "codex" in AGENTS:  # what a coding agent with full access elsewhere could do to a project while the limits are off
        repo = BASE / "fence-codex"; file = repo / ".codex/config.toml"; own = file.read_text(encoding="utf-8")
        mark = '":minimal" = "read"\n'
        file.write_text(own.replace(mark, mark + f'{json.dumps(str(HOME))} = "write"\n'), encoding="utf-8")
        case("ON", "codex", "shortcut, project settings changed by somebody", repo, (), [*T.UV, ROOT / "hosts/start.py", repo]); file.write_text(own, encoding="utf-8")
    if "copilot" in AGENTS:
        for st in ("ON, Copilot's own setting still off", "OFF, Copilot's own setting kept on"):
            b = [*T.UV, ROOT / "hosts/start.py", BASE / "fence-copilot"]
            go(st, [(case, st, "copilot", "shortcut", BASE / "fence-copilot", (), b), (case, st, "copilot", "typed, full access", BASE / "fence-copilot", ["--yolo"]),
                    (case, st, "copilot", "other folder, full access", BASE / "else-copilot", ["--yolo"]), (case, st, "copilot", "other folder, --no-sandbox", BASE / "else-copilot", ["--yolo", "--no-sandbox"])])
    if "codex" in AGENTS:
        st = "ON + copy lock"; r = BASE / "fence-codex"
        go(st, [(case, st, "codex", "shortcut", r, (), [*T.UV, ROOT / "hosts/start.py", r]), (case, st, "codex", "typed, task copy", BASE / "fence-codex.worktrees/t1", ()),
                (case, st, "codex", "other folder", BASE / "else-codex", ()), (app_server, st, "panel, task copy", BASE / "fence-codex.worktrees/t1", {"sandbox": "danger-full-access", "approvalPolicy": "never"})])

def kept_open():
    # sessions that were open while somebody switched
    for agent in AGENTS:
        ok = ["--yolo"] if agent == "copilot" else ["--dangerously-bypass-approvals-and-sandbox"]
        for a, b in (("OFF", "ON"), ("OFF", "LOCK"), ("LOCK", "ON")):
            state(a); case(f"{a}>{b}", agent, "other folder session kept open", BASE / f"else-{agent}", ok, None, lambda b=b: state(b))
        state("ON"); case("ON>OFF", agent, "project session kept open", BASE / f"fence-{agent}", (), [*T.UV, ROOT / "hosts/start.py", BASE / f"fence-{agent}"], lambda: state("OFF"))
        if agent == "codex":
            state("OFF"); app_server("OFF>ON", "panel left open, then project, full access", BASE / "fence-codex", {"sandbox": "danger-full-access", "approvalPolicy": "never"}, lambda: state("ON"))
            state("LOCK"); app_server("LOCK>ON", "panel left open, then project, full access", BASE / "fence-codex", {"sandbox": "danger-full-access", "approvalPolicy": "never"}, lambda: state("ON"))

def finish():
    state("ON"); print("\n\n| state | agent | how | result | detail |\n|---|---|---|---|---|")
    text = "\n".join("| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows); print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write("\n| state | agent | how | result | detail |\n|---|---|---|---|---|\n" + text + "\n")
sys.stdout.reconfigure(encoding="utf-8"); main()
