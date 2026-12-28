"""An experiment: which of a project's rules reach Antigravity's main agent and its subagents. Not part of AIGenEnv."""
import json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(sys.argv[1]); sys.path[:0] = [str(ROOT / p) for p in ("tests/pc", "hosts", "scripts")]
import try_agents as T
base = Path(sys.argv[2]); os.environ["PATH"] += os.pathsep + str(Path.home() / ".local/bin")
SIZES = {"small": ["--archetype", "pc-app-python"], "large": ["--archetype", "web-api", "--modules", "rag,ai-local,docgen"]}
shown = False

def parts(text, limit):
    found, now = [], ""
    for piece in re.split(r"(?m)^(?=## )", text):
        if now and len((now + piece).encode()) > limit: found.append(now); now = ""
        now += piece
    return [*found, now]

def fill(schema):
    given = {}
    for name, kind in schema.get("properties", {}).items():
        low, form = name.lower(), str(kind.get("type", "")).lower()
        if form == "array" and kind.get("items", {}).get("properties"): given[name] = [fill(kind["items"])]
        elif form == "object" and kind.get("properties"): given[name] = fill(kind)
        elif form == "string": given[name] = "builder" if ("type" in low or "agent" in low or low in ("name", "role")) and not kind.get("enum") else (kind["enum"][0] if kind.get("enum") else "go")
        elif name in schema.get("required", []): given[name] = {"integer": 1, "number": 1, "boolean": False, "array": []}.get(form, "go")
    return given

for size, options in SIZES.items():
    for variant in ("now", "design"):
        repo = base / f"{size}-{variant}"
        subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
        for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", str(repo), "config", k, v], check=True)
        made = T.set_up(repo, "--agent", "antigravity", *options, "--not-isolated"); assert made.returncode == 0, made.stdout + made.stderr
        T.trust("antigravity", repo)
        folder = repo / ".agents/rules"; marks = []; names = {}
        for f in sorted(folder.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            text = "".join(p.rstrip() + f"\n\nMARK-{f.stem}-{n:02}\n\n" for n, p in enumerate(parts(text, 6000)))
            marks += re.findall(r"MARK-\S+", text); f.unlink()
            if variant == "now": f.write_text(text, encoding="utf-8"); names[f.name] = [f.name]; continue
            module = f.stem.startswith("module-"); names[f.name] = []
            for n, p in enumerate(parts(text, 20000)):
                front = f"---\ntrigger: {'model_decision' if module else 'always_on'}\ndescription: Rules of this project, {f.stem} part {n + 1}. Read the whole file before the first change of a session.\n---\n\n"
                new = f"{f.stem}-{n + 1}.md"; (folder / new).write_text(front + p, encoding="utf-8"); names[f.name].append(new)
        for d in repo.glob(".agents/agents/*/agent.md"):
            t = d.read_text(encoding="utf-8")
            if variant == "design":
                for old, new in names.items():
                    t = re.sub(rf"(?m)^(\s*- .*rules/){re.escape(old)}(.*)$", lambda m: "\n".join(f"{m[1]}{x}{m[2]}" for x in new), t)
                    t = t.replace(f'"//.agents/rules/{old}"', ", ".join(f'"//.agents/rules/{x}"' for x in new))
            d.write_text(t, encoding="utf-8")
        print("AGENT", (repo / ".agents/agents/builder/agent.md").read_text(encoding="utf-8")[:700].replace("\n", " | "))
        requests = []
        def answer(talk, request):
            global shown
            requests.append(json.dumps(request, ensure_ascii=False))
            tools = {t["name"]: t for g in request.get("tools", []) for t in g.get("functionDeclarations", [])}
            sub = next((t for n, t in tools.items() if "subagent" in n and ("invoke" in n or "start" in n or "run" in n)), None) or next((t for n, t in tools.items() if "subagent" in n), None)
            if not shown and tools: shown = True; print("TOOLS", list(tools)); print("SUB", json.dumps(sub)[:2500])
            answers = [p for c in request.get("contents", []) for p in c.get("parts", []) if "functionResponse" in p]
            if answers: print("ANSWER", json.dumps(answers[-1])[:400])
            part = {"text": "done"}
            if sub and not answers and len(requests) < 2: part = {"functionCall": {"name": sub["name"], "args": fill(sub.get("parametersJsonSchema") or sub.get("parameters") or {})}}
            return {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}}
        T.gemini_answer = answer
        server = T.serve(T.Conversation([])); opts, env = T.start_options("antigravity", f"http://127.0.0.1:{server.server_port}")
        try: out = subprocess.run(["agy", "--no-server", *opts], cwd=repo, env={**os.environ, **env, "AIGENENV_WORKTREES": str(repo) + ".worktrees"}, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=40).stdout[-300:]
        except subprocess.TimeoutExpired: out = "timeout"
        server.shutdown()
        print("OUT", out)
        for n, r in enumerate(requests):
            got = [m for m in marks if m in r]
            print(f"RESULT {size} {variant} request {n} {len(r)} bytes, builder text {'yes' if 'builder' in r[:4000] else 'no'}: {len(got)}/{len(marks)}; missing {[m[5:] for m in marks if m not in got][:3]}", flush=True)
            for m in re.findall(r"[^\\]*(?:rules/module|rules/GLOBAL)[^\\]*", r)[:5]: print("   POINTER", m[:260])
