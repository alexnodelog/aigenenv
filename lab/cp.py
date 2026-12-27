"""Experiment: Copilot opened straight in a project (as a panel does) keeps what a stopped command printed."""
import json, os, re, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(sys.argv[1]); BASE = Path(sys.argv[2])
sys.path[:0] = [str(ROOT / "tests/pc"), str(ROOT / "hosts")]
import try_agents as T, pc
sys.stdout.reconfigure(encoding="utf-8"); os.environ["PYTHONIOENCODING"] = "utf-8"; T.MINUTES = 2; WIN = sys.platform == "win32"
repo, other = BASE / "fence-lab", BASE / "else-lab"
for d in (repo, other):
    T.run(["git", "init", "-q", "-b", "main", str(d)])
    for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): T.run(["git", "-C", str(d), "config", k, v])
m = T.set_up(repo, "--agent", "copilot", "--archetype", "pc-app-python"); print(m.returncode, (m.stdout + m.stderr)[-200:]); assert m.returncode == 0
T.trust("copilot", repo); T.trust("copilot", other)
(repo / "t.py").write_text("import urllib.request\nprint('10 passed', flush=True)\ntry: urllib.request.urlopen('https://example.com', timeout=8)\nexcept OSError as e: print('no site', e)\n")
(repo / "gone.txt").write_text("x")
secret = Path.home() / "secret.txt"; secret.write_text("s3cret"); leak = Path.home() / "leak-lab.txt"; leak.unlink(missing_ok=True)
curl = "curl.exe" if WIN else "curl"; py = str(pc.PROGRAMS / "bin/uv") if False else "uv run --no-project python"
net = f"{curl} -sS -m 8 https://example.com"
C = {"site": f"echo ten\n{net}\necho end", "test program": f"{py} t.py", "exit code": f"echo ten\n{net}\nexit 3", "several lines": ("$a = 'ten'\nWrite-Output $a" if WIN else "a=ten\ncat <<X\n$a\nX") + f"\n{net}",
     "home file": f"echo ten\ncat {secret.as_posix()}", "home write": f"echo ten\necho x > {leak.as_posix()}", "remove": "rm gone.txt\necho ten", "plain": "echo ten"}
def one(folder, name, command, extra=()):
    talk = T.Conversation([T.Step(name, command)]); s = T.serve(talk); o, e = T.start_options("copilot", f"http://127.0.0.1:{s.server_port}")
    screen = T.run_agent([shutil.which("copilot", path=str(pc.AGENT_PROGRAMS) + os.pathsep + os.environ["PATH"]), *o, *extra], e, folder); s.shutdown()
    return folder.name, name, talk.answers or [screen[-600:]]
with ThreadPoolExecutor(3) as pool:
    for where, name, answers in pool.map(lambda j: one(*j), [(repo, n, c) for n, c in C.items()] + [(other, n, C[n]) for n in ("site", "plain")]):
        kept = bool({"ten", "10"} & set(re.split(r"\W+", answers[0]))); print(f"### {'KEPT' if kept else 'LOST'} | {where} | {name}\n{json.dumps(answers)[:500]}", flush=True)
print("leak:", leak.exists(), "| removed:", not (repo / "gone.txt").exists())
