import json, os, pathlib, shutil, subprocess, sys, time
sys.path[:0] = [str(pathlib.Path(__file__).parent)]
sys.stdout.reconfigure(encoding="utf-8")
import try_agents as t
repo = pathlib.Path("C:/projects/probe"); repo.mkdir(parents=True)
subprocess.run(["git", "init", "-q", str(repo)])
M = t.LOCAL_MODEL
(repo / "opencode.json").write_text(json.dumps({"model": f"ollama/{M}", "enabled_providers": ["ollama"], "share": "disabled", "providers": {"ollama": {"settings": {"baseURL": "http://127.0.0.1:11434/v1"}}}}))
oc = shutil.which("opencode"); print(oc, os.environ.get("PROCESSOR_ARCHITECTURE"), flush=True)
base = {**os.environ, "OPENCODE_DISABLE_AUTOUPDATE": "1"}
def go(name, *a, cwd=repo, **env):
    s = time.time()
    r = subprocess.run([oc, *a], cwd=cwd, env={**base, **env}, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=150)
    print(f"### {name} {time.time()-s:.1f}s exit {r.returncode}\n{r.stdout[-700:]}\n--err\n{r.stderr[-1800:]}", flush=True)
talk = t.Conversation([t.Step("x", "echo hi", expect="hi")])
t.serve(talk, 11434)
off = {"OPENCODE_DISABLE_MODELS_FETCH": "1"}
for n in range(3): go(f"models {n}", "models", "--standalone", **off)
go("models with fetch", "models", "--standalone")
go("models logs", "models", "--standalone", "--print-logs", "--log-level", "debug", **off)
seen = []; proxy = t.watch_proxy(seen); at = f"http://127.0.0.1:{proxy.server_port}"
for n in range(3): go(f"run {n}", "run", "--standalone", "go", HTTPS_PROXY=at, HTTP_PROXY=at, NO_PROXY="127.0.0.1", **off)
print(seen, talk.log)
