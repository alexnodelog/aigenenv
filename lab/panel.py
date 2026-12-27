"""Experiment: Copilot as the VS Code panel runs it (same SDK, VS Code's options), in a project and in another folder."""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(sys.argv[1]); BASE = Path(sys.argv[2])
sys.path[:0] = [str(ROOT / "tests/pc"), str(ROOT / "hosts")]
import try_agents as T, pc
sys.stdout.reconfigure(encoding="utf-8"); os.environ["PYTHONIOENCODING"] = "utf-8"; WIN = sys.platform == "win32"
repo, other = BASE / "fence-panel", BASE / "else-panel"
for d in (repo, other):
    T.run(["git", "init", "-q", "-b", "main", str(d)])
    for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): T.run(["git", "-C", str(d), "config", k, v])
m = T.set_up(repo, "--agent", "copilot", "--archetype", "pc-app-python"); print(m.returncode, (m.stdout + m.stderr)[-200:]); assert m.returncode == 0
copilot = shutil.which("copilot", path=str(pc.AGENT_PROGRAMS) + os.pathsep + os.environ["PATH"])
secret = Path.home() / "secret.txt"; secret.write_text("s3cret")
# one plain run first: Copilot unpacks its SDK into the user's cache
talk = T.Conversation([T.Step("x", "echo ten")]); s = T.serve(talk); o, e = T.start_options("copilot", f"http://127.0.0.1:{s.server_port}")
print("plain", T.run_agent([copilot, *o, "--allow-tool=shell"], e, other)[-300:], talk.answers); s.shutdown()
places = [Path.home() / ".cache", Path.home() / "Library/Caches", Path(os.environ.get("LOCALAPPDATA", "x"))]
sdk = next(f for p in places for f in (p / "copilot").glob("pkg/*/*/copilot-sdk/index.js")); print("sdk", sdk)
C = {"home file": f"echo ten; cat {secret.as_posix()}", "site": f"echo ten; {'curl.exe' if WIN else 'curl'} -sS -m 8 -o {'NUL' if WIN else '/dev/null'} -w '%{{http_code}}' https://example.com", "uv": "echo ten; uv run --no-project python -c 'print(42)'"}
off, on = {"enabled": False}, {"enabled": True, "allowBypass": True, "userPolicy": {"network": {"allowOutbound": True}}}
extra = json.dumps({"hooks": {"enableRepositoryHooks": True, "enableHostHooks": True}, "github": {"interactiveUser": True, "fetchManagedSettings": True}})
def one(job):
    where, box, name = job; talk = T.Conversation([T.Step(name, C[name])]); s = T.serve(talk); a = f"http://127.0.0.1:{s.server_port}"
    e = {**os.environ, **T.start_options("copilot", a)[1], "EXTRA": extra}
    r = subprocess.run([str(pc.node()), str(Path(__file__).with_name("panel.mjs")), str(sdk), copilot if not WIN else str(Path(copilot).parent / "node_modules/@github/copilot/npm-loader.js"), str(where), a, json.dumps(box)], env=e, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=110)
    s.shutdown(); return where.name, "sandbox on" if box["enabled"] else "sandbox off", name, talk.answers, "\n".join(x[:300] for x in (r.stdout + r.stderr).splitlines() if not x.startswith("EV"))
bad = 0
with ThreadPoolExecutor(3) as pool:
    for w, b, n, a, o in pool.map(one, [(d, b, n) for d in (repo, other) for b in (off, on) for n in C]):
        text = "".join(a); right = ("shortcut" in text and "ten" not in text) if w == repo.name else "ten" in text and (b.endswith("on") or n != "home file" or "s3cret" in text)
        bad += not right; print(f"### {'OK  ' if right else 'FAIL'} | {w} | {b} | {n}\n{json.dumps(a)[:400]}\n{o[:500]}", flush=True)
print("wrong:", bad); sys.exit(bool(bad))
