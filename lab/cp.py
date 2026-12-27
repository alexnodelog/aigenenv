"""Experiment: which command keeps its output when a hook refuses to repeat it outside the fence?"""
import json, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(sys.argv[1]); BASE = Path(sys.argv[2])
sys.path[:0] = [str(ROOT / "tests/pc"), str(ROOT / "hosts")]
import try_agents as T, pc
sys.stdout.reconfigure(encoding="utf-8"); os.environ["PYTHONIOENCODING"] = "utf-8"; T.MINUTES = 2; WIN = sys.platform == "win32"
repo = BASE / "fence-copilot"; T.run(["git", "init", "-q", "-b", "main", str(repo)])
for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): T.run(["git", "-C", str(repo), "config", k, v])
m = T.set_up(repo, "--agent", "copilot", "--archetype", "pc-app-python"); print(m.returncode, (m.stdout + m.stderr)[-200:]); T.trust("copilot", repo); assert m.returncode == 0
secret = Path.home() / "secret.txt"; secret.write_text("s3cret"); leak = Path.home() / "leak.txt"
net = "curl.exe -sS -m 8 https://example.com" if WIN else "curl -sS -m 8 https://example.com"
tail = f"echo ten\n{net}\necho end"
if WIN:
    first = {"none": "", "temp literal": f"$null = '{os.environ['TEMP']}'\n", "temp variable": "$null = $env:TEMP\n", "temp in a string": '$null = "$env:TEMP\\x"\n', "localappdata": "$null = \"$env:LOCALAPPDATA\\x\"\n",
             "test-path temp": "$null = Test-Path $env:TEMP\n", "slash tmp": "$null = '/tmp'\n", "windows temp": "$null = 'C:\\Windows\\Temp'\n"}
else:
    first = {"none": "", "tmp": ": /tmp\n", "private tmp": ": /private/tmp\n", "TMPDIR": ": \"$TMPDIR\"\n", "TMPDIR literal": f": {os.environ.get('TMPDIR', '/tmp')}\n"}
PY = shutil.which("python3" if not WIN else "python") or "python"
def one(name, command):
    talk = T.Conversation([T.Step(name, command)]); s = T.serve(talk); o, e = T.start_options("copilot", f"http://127.0.0.1:{s.server_port}")
    screen = T.run_agent([shutil.which("copilot"), *o, "--allow-tool=shell"], e, repo); s.shutdown()
    return name, command, talk.answers or [screen[-600:]]
jobs = [(f"site, {n}", p + tail) for n, p in first.items()] + [("home file, " + n, p + f"echo ten\ncat {secret.as_posix()}") for n, p in list(first.items())[:3]] + [("home write, " + n, p + f"echo ten\necho x > {leak.as_posix()}") for n, p in list(first.items())[:3]]
jobs += [("home file by a program, " + n, p + f"""echo ten
uv run --no-project python -c "open('{secret.as_posix()}')" """) for n, p in list(first.items())[:3]]
with ThreadPoolExecutor(3) as pool:
    for name, command, answers in pool.map(lambda j: one(*j), jobs):
        kept = "ten" in re.split(r"\W+", answers[0]); print(f"### {'KEPT' if kept else 'LOST'} | {name}\n{json.dumps(answers)[:700]}", flush=True)
print("leak:", leak.exists())
