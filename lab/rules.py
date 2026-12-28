"""An experiment: which of a project's rules reach Antigravity's main agent and its subagents. Not part of AIGenEnv."""
import json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(sys.argv[1]); sys.path[:0] = [str(ROOT / p) for p in ("tests/pc", "hosts", "scripts")]
import try_agents as T
import try_light as L
base = Path(sys.argv[2]); os.environ["PATH"] += os.pathsep + str(Path.home() / ".local/bin")
SIZES = {"small": ["--archetype", "pc-app-python"], "large": ["--archetype", "web-api", "--modules", "rag,ai-local,docgen"]}

def parts(text, limit):
    found, now = [], ""
    for piece in re.split(r"(?m)^(?=## )", text):
        if now and len((now + piece).encode()) > limit: found.append(now); now = ""
        now += piece
    return [*found, now]

for size, options in SIZES.items():
    for variant in ("now", "always", "split", "agents-md"):
        repo = base / f"{size}-{variant}"
        subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
        for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", str(repo), "config", k, v], check=True)
        made = T.set_up(repo, "--agent", "antigravity", *options, "--not-isolated"); assert made.returncode == 0, made.stdout + made.stderr
        T.trust("antigravity", repo)
        folder = repo / ".agents/rules"; marks = {}; total = 0
        files = sorted(folder.glob("*.md"))
        texts = {f.name: f.read_text(encoding="utf-8") for f in files}
        for name, text in texts.items():
            for n, piece in enumerate(parts(text, 6000)):
                marks[f"MARK-{name}-{n:02}"] = 0
            pieces = parts(text, 6000)
            texts[name] = "".join(p.rstrip() + f"\n\nMARK-{name}-{n:02}\n\n" for n, p in enumerate(pieces))
            total += len(texts[name].encode())
        for f in files: f.unlink()
        front = "---\ntrigger: always_on\n---\n\n"
        if variant == "agents-md":
            own = repo / "AGENTS.md"; own.write_text(own.read_text(encoding="utf-8") + "\n".join(texts.values()), encoding="utf-8")
        else:
            for name, text in texts.items():
                if variant == "split":
                    for n, p in enumerate(parts(text, 20000)): (folder / f"{Path(name).stem}-{n + 1}.md").write_text(front + p, encoding="utf-8")
                else: (folder / name).write_text((front if variant == "always" else "") + text, encoding="utf-8")
        talk = T.Conversation([T.Step("x", "git --version", folder=repo)])
        server = T.serve(talk); opts, env = T.start_options("antigravity", f"http://127.0.0.1:{server.server_port}")
        # Straight to the program: the start command would refuse the changed files.
        out = subprocess.run(["agy", "--no-server", *opts], cwd=repo, env={**os.environ, **env}, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=150)
        server.shutdown()
        got = [m for m in marks if m in talk.first]
        print(f"RESULT {size} {variant}: rules {total} bytes, request {len(talk.first)}, reached {len(got)}/{len(marks)}; missing {[m for m in marks if m not in got]}", flush=True)
        if variant != "now":
            for m in re.findall(r"[^\n]{0,200}(?:demoted|truncated|read on demand|pointer)[^\n]{0,200}", talk.first.replace("\\n", "\n"))[:4]: print("   NOTE", m[:400])
