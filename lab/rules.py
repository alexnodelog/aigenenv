"""An experiment: which of a project's rules reach Antigravity's main agent and its subagents. Not part of AIGenEnv."""
import json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(sys.argv[1]); sys.path[:0] = [str(ROOT / p) for p in ("tests/pc", "hosts", "scripts")]
import try_agents as T
base = Path(sys.argv[2]); os.environ["PATH"] += os.pathsep + str(Path.home() / ".local/bin")
for f in [ROOT / "GLOBAL_RULES.md", *(ROOT / "rules").glob("*.md")]:
    text = f.read_text(encoding="utf-8"); n = 0; out = ""
    for piece in re.split(r"(?m)^(?=##+ )", text):
        out += piece
        if len(out) > (n + 1) * 5000: out = out.rstrip() + f"\n\nMARK-{f.stem}-{n:02}\n\n"; n += 1
    f.write_text(out.rstrip() + f"\n\nMARK-{f.stem}-end\n", encoding="utf-8")
def fill(schema):
    given = {}
    for name, kind in schema.get("properties", {}).items():
        low, form = name.lower(), str(kind.get("type", "")).lower()
        if form == "array" and kind.get("items", {}).get("properties"): given[name] = [fill(kind["items"])]
        elif form == "object" and kind.get("properties"): given[name] = fill(kind)
        elif form == "string": given[name] = kind["enum"][0] if kind.get("enum") else "builder" if low == "typename" else "go"
        elif name in schema.get("required", []): given[name] = {"integer": 1, "number": 1, "boolean": False, "array": []}.get(form, "go")
    return given
for archetype, modules in (("pc-app-python", ""), ("web-python", ""), ("web-ts", "ai-api"), ("web-api", "rag,ai-local,docgen"), ("mobile", "")):
    repo = base / archetype
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", str(repo), "config", k, v], check=True)
    made = T.set_up(repo, "--agent", "antigravity", "--archetype", archetype, *(["--modules", modules] if modules else []), "--not-isolated"); assert made.returncode == 0, made.stdout + made.stderr
    T.trust("antigravity", repo)
    rules = json.loads((repo / ".aigenenv/project.json").read_text())["rules"]
    marks = [m for r in rules for m in re.findall(r"MARK-\S+", (repo / r).read_text(encoding="utf-8"))]
    print("PARTS", {f.name: f.stat().st_size for f in sorted((repo / ".agents/rules").glob("*"))})
    requests, second = [], {"done": False}
    def answer(talk, request):
        requests.append(request)
        sub = next((t for g in request.get("tools", []) for t in g.get("functionDeclarations", []) if t["name"] == "invoke_subagent"), None)
        part = {"text": "done"}
        got = [p["functionResponse"] for c in request.get("contents", []) for p in c.get("parts", []) if "functionResponse" in p and p["functionResponse"]["name"] == "read_file"]
        if got and not second.get("read"): second["read"] = True; print("READ", len(json.dumps(got[-1])), [m[5:] for m in marks if m in json.dumps(got[-1])], json.dumps(got[-1])[:300], json.dumps(got[-1])[-300:])
        if sub and not second.get("asked"):
            second["asked"] = True; tool = next(t for g in request["tools"] for t in g["functionDeclarations"] if t["name"] == "read_file")
            schema = tool.get("parametersJsonSchema") or tool.get("parameters"); print("READ TOOL", json.dumps(tool)[:1200])
            args = {k: str(repo / rules[-1 if archetype != "web-api" else 2]) for k in schema["properties"] if "path" in k.lower() or "file" in k.lower()}
            part = {"functionCall": {"name": "read_file", "args": fill({**schema, "properties": {k: v for k, v in schema["properties"].items() if k in schema.get("required", [])}}) | args}}
        elif sub and not second["done"]: second["done"] = True; part = {"functionCall": {"name": sub["name"], "args": fill(sub.get("parametersJsonSchema") or sub.get("parameters") or {})}}
        return {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}}
    T.gemini_answer = answer
    server = T.serve(T.Conversation([])); opts, env = T.start_options("antigravity", f"http://127.0.0.1:{server.server_port}")
    try: subprocess.run(["agy", "--no-server", *opts], cwd=repo, env={**os.environ, **env, "AIGENENV_WORKTREES": str(repo) + ".worktrees"}, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=40)
    except subprocess.TimeoutExpired: print("timeout")
    server.shutdown()
    seen = set()
    for r in requests:
        text = json.dumps(r, ensure_ascii=False); who = "main" if "invoke_subagent" in json.dumps(r.get("tools", [])) else "subagent"
        if who in seen: continue
        seen.add(who); got = {m for m in marks if m in text}; want = [m for m in marks if "-module-" not in m]
        print(f"RESULT {archetype} {who}: {len([m for m in want if m in got])}/{len(want)} of GLOBAL and archetype, missing {[m[5:] for m in want if m not in got]}; list to read {'Rule files to read first' in text}, {sum(('- `' + x + '`') in text for x in rules)}/{len(rules)}", flush=True)
