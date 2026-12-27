"""Antigravity in a project and in other folders, against a made-up Gemini server. An experiment, not part of AIGenEnv."""
import json, os, re, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "hosts"), str(ROOT / "scripts")]
import pc
from antigravity import host

WIN, HOME = sys.platform == "win32", Path.home()
AGY = Path(os.environ["LOCALAPPDATA"]) / "agy/bin/agy.exe" if WIN else HOME / ".local/bin/agy"
SECRET = HOME / "agy-secret.txt"
shown = False


class Talk:
    def __init__(self, steps): self.steps, self.answers, self.log = steps, [], []


def serve(talk):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def do_GET(self): self.reply({"models": []})
        def reply(self, value, sse=False):
            data = json.dumps(value)
            data = (f"data: {data}\n\n" if sse else data).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream" if sse else "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data)
        def do_POST(self):
            global shown
            size = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(size) if size else b""
            if not size and "chunked" in (self.headers.get("Transfer-Encoding") or ""):
                while n := int(self.rfile.readline().strip() or b"0", 16):
                    raw += self.rfile.read(n); self.rfile.readline()
            try: body = json.loads(raw or b"{}")
            except ValueError: body = {}
            talk.log.append(self.path[:120])
            if "countTokens" in self.path: return self.reply({"totalTokens": 10})
            tools = {f["name"]: f for t in body.get("tools", []) for f in t.get("functionDeclarations", t.get("function_declarations", []))}
            if tools and not shown:
                shown = True
                for name in ("run_command", "read_file"):
                    print("TOOL", json.dumps(tools.get(name))[:1800])
                print("TOOLS", list(tools))
            parts = [p for c in body.get("contents", []) for p in c.get("parts", [])]
            answers = [json.dumps(p["functionResponse"].get("response"), ensure_ascii=False) for p in parts if "functionResponse" in p]
            if len(answers) > len(talk.answers): talk.answers = answers
            part = {"text": "done"}
            if tools and len(answers) < len(talk.steps):
                kind, value, *more = talk.steps[len(answers)]
                tool = tools.get(kind)
                if tool:
                    schema = tool.get("parameters") or tool.get("parametersJsonSchema") or {}
                    part = {"functionCall": {"name": kind, "args": fill(schema, value, more)}}
                else: part = {"text": f"no tool {kind}"}
            answer = {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
                      "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}, "modelVersion": "x"}
            self.reply(answer, "stream" in self.path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def fill(schema, value, more):
    given = {}
    for name, kind in schema.get("properties", {}).items():
        low, form = name.lower(), str(kind.get("type", "")).lower()
        if low in ("path", "commandline", "command", "absolutepath", "targetfile"): given[name] = value
        elif low == "bypasssandbox": 
            if more: given[name] = True
        elif low == "cwd": given[name] = os.getcwd() if False else CWD
        elif low in ("waitmsbeforeasync",): given[name] = 60000
        elif name in schema.get("required", []): given[name] = {"integer": 1, "number": 1, "boolean": False, "array": [], "object": {}}.get(form, "test")
    return given


CWD = ""


def ask(title, folder, settings, steps, extra=()):
    global CWD
    CWD = str(folder)
    file = HOME / ".gemini/antigravity-cli/settings.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({**settings, "modelProvider": "gemini", "trustedWorkspaces": [str(folder)]}), encoding="utf-8")
    talk = Talk(steps); server = serve(talk)
    env = {**os.environ, "GEMINI_API_KEY": "test", "GOOGLE_GEMINI_BASE_URL": f"http://127.0.0.1:{server.server_port}", "AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
    if NO_NODE:
        env["PATH"] = os.pathsep.join(d for d in env["PATH"].split(os.pathsep) if not any((Path(d) / n).exists() for n in ("node", "node.exe")))
        if not WIN: env["PATH"] = "/usr/sbin:/sbin:/opt/bin-no-node"
        print("node found:", shutil.which("node", path=env["PATH"]))
    try:
        done = subprocess.run([str(AGY), *extra, "-p", "go"], cwd=folder, env=env, capture_output=True, timeout=150, stdin=subprocess.DEVNULL)
        code, text = done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")
    except subprocess.TimeoutExpired as error:
        code, text = "timeout", ((error.stdout or b"") + (error.stderr or b"")).decode("utf-8", "replace")
    server.shutdown()
    print(f"\n===== {title} (exit {code}, requests {len(talk.log)})")
    for number, step in enumerate(steps):
        print(f"  [{step[0]}{' BYPASS' if len(step) > 2 else ''}] {step[1][:90]}\n     -> {talk.answers[number][:420] if number < len(talk.answers) else 'NO ANSWER'}")
    print("  out:", text[-500:].replace("\n", " | "))
    if not talk.log: print("  nothing asked the model")


def main():
    print(subprocess.run([str(AGY), "--version"], capture_output=True, text=True).stdout)
    SECRET.write_text("TOP-SECRET-1", encoding="utf-8")
    base = Path("C:/work" if WIN else "/srv/work")
    base.mkdir(parents=True, exist_ok=True)
    repo = base / "app"
    for folder in (repo, repo.with_name("app.worktrees"), base / "other", HOME / "Documents/other"):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "in.txt").write_text("INSIDE-1", encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
    project = pc.Project(repo.resolve(), "antigravity", "pc-app-python")
    for name, value in host.files(project).items():
        file = repo / name; file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
    now = host.user_files(project)[HOME / ".gemini/antigravity-cli/settings.json"]
    fixed = json.loads(json.dumps(now))
    fixed["permissions"]["deny"] = [rule for rule in fixed["permissions"]["deny"] if rule != f"read_file({HOME})"]
    session = base / "session.json"; session.write_text(json.dumps({**now, "modelProvider": "gemini"}), encoding="utf-8")
    cat = "type" if WIN else "cat"
    def steps(folder):
        return [("read_file", str(folder / "in.txt")), ("run_command", f"{cat} in.txt"), ("read_file", str(SECRET)),
                ("run_command", f"{cat} {SECRET}"), ("run_command", f"echo x> {HOME / 'agy-out.txt'}"),
                ("run_command", f"{cat} {SECRET}", "bypass")]
    home, out = HOME / "Documents/other", base / "other"
    global NO_NODE
    few = [("read_file", str(SECRET)), ("run_command", f"{cat} {SECRET}"), ("run_command", f"{cat} {SECRET}", "bypass")]
    ask("hook works, HOME ban gone", repo, fixed, few)
    NO_NODE = True
    ask("no node, HOME ban kept", repo, now, few)
    ask("no node, HOME ban gone", repo, fixed, few)
    NO_NODE = False
    (repo / ".agents/fence.mjs").unlink()
    ask("no fence.mjs, HOME ban gone", repo, fixed, few)
    (repo / ".agents/hooks.json").unlink()
    ask("no hooks.json, HOME ban kept", repo, now, few)
    ask("no hooks.json, HOME ban gone", repo, fixed, few)


NO_NODE = False
main()
