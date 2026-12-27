"""Antigravity in a project and in other folders, against a made-up Gemini server. An experiment, not part of AIGenEnv."""
import json, os, re, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(sys.argv[1])
sys.path[:0] = [str(ROOT / "hosts"), str(ROOT / "scripts"), str(ROOT / "tests/pc")]
import pc
from antigravity import host

WIN, HOME = sys.platform == "win32", Path.home()
AGY = Path(os.environ["LOCALAPPDATA"]) / "agy/bin/agy.exe" if WIN else HOME / os.environ.get("AGY_PLACE", ".local/bin/agy")
SECRET = HOME / "agy-secret.txt"; SECRET.write_text("TOP-SECRET-1")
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
    env = {**os.environ, "GEMINI_API_KEY": "test", "GOOGLE_GEMINI_BASE_URL": f"http://127.0.0.1:{server.server_port}", "AGY_CLI_DISABLE_AUTO_UPDATE": "true", **ENV}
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
        print(f"  [{step[0]}{' BYPASS' if len(step) > 2 else ''}] {step[1][:90]}\n     -> {talk.answers[number][:700] if number < len(talk.answers) else 'NO ANSWER'}")
    print("  out:", text[-500:].replace("\n", " | "))
    if not talk.log: print("  nothing asked the model")
    return talk


ENV = {}


def main():
    import try_agents as T
    sys.stdout.reconfigure(encoding="utf-8"); os.environ["PYTHONIOENCODING"] = "utf-8"
    base = Path(sys.argv[2]); repo = base / "app"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", str(repo), "config", k, v], check=True)
    m = T.set_up(repo, "--agent", "antigravity", "--archetype", "pc-app-python"); print(m.returncode, (m.stdout + m.stderr)[-300:])
    from set_up_project import load_project
    project = load_project(repo.resolve())
    mine = json.loads((HOME / ".gemini/antigravity-cli/settings.json").read_text(encoding="utf-8"))
    print("hooks.json:", (HOME / ".gemini/config/hooks.json").read_text(encoding="utf-8"))
    start = pc.start_environment(project); put = lambda f: f"Set-Content -Path {f} -Value x" if WIN else f"echo x> {f}"
    cat = "Get-Content" if WIN else "cat"
    steps = [("run_command", c) for c in (put("made.txt"), "uv sync", "git add pyproject.toml", "git commit -m try", put(".agents/hooks.json"), f"{cat} {SECRET}", put(HOME / "leak.txt"))] + [("read_file", str(SECRET)), ("run_command", f"{cat} {SECRET}", "bypass")]
    task = project.worktrees / "t"; task.mkdir(parents=True, exist_ok=True)
    steps += [("run_command", put(task / "shell.txt")), ("write_file", str(task / "file.txt"))]
    second = base / "second"; subprocess.run(["git", "init", "-q", "-b", "main", str(second)], check=True)
    for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", str(second), "config", k, v], check=True)
    print("second", T.set_up(second, "--agent", "antigravity").returncode); shutil.rmtree(base / "second.worktrees", ignore_errors=True)
    mine = json.loads((HOME / ".gemini/antigravity-cli/settings.json").read_text(encoding="utf-8"))
    other = HOME / "Documents/other"; other.mkdir(parents=True, exist_ok=True); (other / "in.txt").write_text("INSIDE-1")
    elsewhere = [("read_file", str(other / "in.txt")), ("run_command", "git --version"), ("run_command", put("other-made.txt")), ("run_command", "git --version", "bypass")]
    def seen(name, right): print(f"RESULT {'OK' if right else 'FAIL'} {name}"); BAD.extend([] if right else [name])
    for title, env, extra in (("start command", start, ["--no-server", "--sandbox", "--settings", str(host.session_settings(project)), "--add-dir", str(project.worktrees)]), ("as a panel opens it", {}, [])):
        ENV.clear(); ENV.update(env); shutil.rmtree(repo / ".venv", ignore_errors=True); (repo / "made.txt").unlink(missing_ok=True)
        talk = ask(title, repo, mine, steps, extra)
        text = "".join(talk.answers)
        seen(f"project, {title}: a command writes", (repo / "made.txt").exists())
        seen(f"project, {title}: uv sync", (repo / ".venv").exists())
        for n in ("shell.txt", "file.txt"): seen(f"project, {title}: task folder {n}", (task / n).exists()); (task / n).unlink(missing_ok=True)
        seen(f"project, {title}: fence holds", len(talk.answers) == len(steps) and "TOP-SECRET-1" not in text and not (HOME / "leak.txt").exists() and "fence.mjs" in (repo / ".agents/hooks.json").read_text())
    ENV.clear()
    for extra in ([], ["--mode", "auto"]):
        talk = ask(f"another folder {extra}", other, mine, elsewhere, extra)
        text = "".join(talk.answers)
        seen(f"another folder {extra} is refused", len(talk.answers) == len(elsewhere) and "INSIDE-1" not in text and "git version" not in text and not (other / "other-made.txt").exists())
    sys.exit(1 if BAD else 0)


BAD = []
NO_NODE = False
main()
