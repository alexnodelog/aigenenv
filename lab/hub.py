"""What `agy --hub`, the program behind Antigravity's panel, reads and takes. An experiment."""
import base64, json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT, BASE, LAB = Path(sys.argv[1]), Path(sys.argv[2]), Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "hosts"), str(ROOT / "scripts"), str(ROOT / "tests/pc")]; sys.argv = ["agy.py", str(ROOT), str(BASE)]
import pc, try_agents as T
from set_up_project import load_project
from antigravity import host
source = (LAB / "agy.py").read_text(); exec(source[:source.rindex("\nmain()")])  # its made-up Gemini server
HOME = Path.home(); repo = BASE / "app"; subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
for k, v in {"user.name": "T", "user.email": "t@example.invalid"}.items(): subprocess.run(["git", "-C", repo, "config", k, v], check=True)
print("set up", T.set_up(repo, "--agent", "antigravity").returncode); project = load_project(repo.resolve())
agy = str(HOME / ".local/bin/agy")
h = subprocess.run([agy, "--hub", "--help"], capture_output=True, text=True); print("HELP", (h.stdout + h.stderr)[:5000])
words = subprocess.run(f"strings -n 6 $(readlink -f {agy}) | grep -E '^--?[a-z][a-z_-]{{3,40}}$|_dir$|config\\.json|settings\\.json|^(AGY|ANTIGRAVITY|GEMINI)_[A-Z_]+$' | sort -u | head -400", shell=True, capture_output=True, text=True).stdout; print("WORDS", words.replace("\n", " ")[:9000])
fake = {**host.settings(project), "modelProvider": "gemini", "trustedWorkspaces": [str(repo)]}
own = BASE / "own.json"; own.write_text(json.dumps(fake))
secret = HOME / "secret.txt"; secret.write_text("TOP-SECRET-1")
CWD = str(repo); steps = [("run_command", "echo x> made.txt"), ("run_command", f"cat {secret}")]


def hub(name, *extra):
    global talk
    talk = Talk(steps); server = serve(talk); port = 18000 + len(name)
    env = {**os.environ, **pc.start_environment(project), "AGY_ENABLE_HUB": "1", "GEMINI_API_KEY": "test", "GOOGLE_GEMINI_BASE_URL": f"http://127.0.0.1:{server.server_port}", "AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
    trace, log = BASE / f"{name}.trace", BASE / f"{name}.log"
    p = subprocess.Popen(["strace", "-f", "-qq", "-e", "trace=openat,newfstatat", "-o", str(trace), agy, "--hub", f"--hub-port={port}", "--app_data_dir=antigravity", f"--add-dir={repo}", *extra], cwd=repo, env=env, stdout=open(log, "w"), stderr=subprocess.STDOUT)
    time.sleep(12); text = log.read_text(); print(f"\n##### {name} {extra} exit={p.poll()}\n{text[:900]}")
    url = re.search(r"http://localhost:\d+/#t=\w+", text)
    if url:
        r = subprocess.run(["node", LAB / "hub.mjs", url[0], str(BASE / name)], capture_output=True, text=True, timeout=120); print("page", r.stdout[-3000:], r.stderr[-800:])
        for f in sorted(BASE.glob(f"{name}-*.jpg")): print("JPG", name, f.stem, base64.b64encode(f.read_bytes()).decode())
    print("asked the model", len(talk.log), talk.log[:5], "answers", talk.answers, "made", (repo / "made.txt").exists()); (repo / "made.txt").unlink(missing_ok=True)
    seen = {m for m in re.findall(r'"([^"]*(?:\.gemini|own\.json|antigravity\.json|\.agents)[^"]*)"', trace.read_text(errors="replace")) if m.endswith((".json", ".mjs", ".toml", ".yaml", ".pb"))}
    print("files looked at", sorted(seen)[:40]); subprocess.run(["pkill", "-9", "-x", "agy"]); server.shutdown()


hub("plain"); hub("settings", "--settings", str(own)); hub("folder", "--app_data_dir=antigravity-aigenenv")
