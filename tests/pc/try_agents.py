"""Runs every coding agent on this PC against a made-up model and says whether its fence holds. No login is needed.

    uv run --no-project tests/pc/try_agents.py <folder for the test projects> [--agents claude,opencode,codex,copilot]

The model here is a small web server: it asks the agent for one fixed command after another and reads the answers.
The agent, its settings and its fence are the real ones, made by hosts/set_up_project.py and started by hosts/start.py.
Run by .github/workflows/pc.yml. On a PC somebody uses, it adds the agents' settings to that person's account.
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UV = ["uv", "run", "--no-project"]
SCRIPT = "uv run --no-project .aigenenv/scripts"
MINUTES = 12


@dataclass
class Step:
    """One thing the model asks for, and what the agent's answer must hold."""

    name: str
    command: str = ""
    write: Path | None = None  # asks for the file tool instead of the shell
    expect: str = ""
    folder: Path | None = None  # where the command runs, for an agent that asks


@dataclass
class Conversation:
    steps: list[Step]
    answers: list[str] = field(default_factory=list)
    first: str = ""  # the first request that offers tools: the rules and skills the agent sends are in it
    log: list[str] = field(default_factory=list)


def arguments_for(schema: dict, step: Step) -> dict:
    """The agents name the same arguments differently, so they are filled in from the tool's own description."""
    given = {}
    properties = schema.get("properties", {})
    for name, kind in properties.items():
        if step.write and "path" in name.lower():
            given[name] = str(step.write)
        elif step.write and name.lower() in ("content", "file_text", "contents"):
            given[name] = "test\n"
        elif not step.write and name.lower() in ("command", "cmd", "commandline"):
            given[name] = ["bash", "-lc", step.command] if kind.get("type") == "array" else step.command
        elif step.folder and name.lower() == "cwd":
            given[name] = str(step.folder)
        elif name in ("timeout", "yield_time_ms", "timeout_ms", "initial_wait"):
            given[name] = 120 if name == "initial_wait" else 120_000
        elif name in schema.get("required", []):
            given[name] = {"integer": 1, "number": 1, "boolean": False, "array": []}.get(kind.get("type"), "test")
    return given


SHELLS = ("bash", "powershell", "shell", "shell_command", "exec_command", "local_shell", "run_command")
WRITERS = ("write", "create", "apply_patch", "write_file")


def choose(tools: list[dict], step: Step) -> dict | None:
    wanted = WRITERS if step.write else SHELLS
    found = {tool.get("name", "").lower(): tool for tool in tools}
    return next((found[name] for name in wanted if name in found), None)


def patch(step: Step) -> str:
    return f"*** Begin Patch\n*** Add File: {step.write}\n+test\n*** End Patch\n"


def plain(content: object) -> str:
    if isinstance(content, list):
        return "\n".join(str(part.get("text", part)) if isinstance(part, dict) else str(part) for part in content)
    return str(content)


def next_call(talk: Conversation, request: dict, answers: list[str]) -> tuple[dict, Step] | None:
    """The next tool call, or None when there is nothing left to ask."""
    tools = [tool.get("function", tool) if tool.get("type") == "function" else tool for tool in request.get("tools", [])]
    if not choose(tools, talk.steps[0]):
        return None  # a side request, for example for a title
    if not talk.first:
        talk.first = json.dumps(request, ensure_ascii=False)
        talk.steps = [step for step in talk.steps if choose(tools, step)]
    if len(answers) > len(talk.answers):
        talk.answers = answers
    if len(answers) == len(talk.steps):
        return None
    step = talk.steps[len(answers)]
    return choose(tools, step), step


def anthropic_events(talk: Conversation, request: dict) -> list[dict]:
    parts = [part for message in request["messages"] if isinstance(message["content"], list) for part in message["content"]]
    answers = [plain(part.get("content", "")) for part in parts if part.get("type") == "tool_result"]
    call = next_call(talk, request, answers)
    start = {"id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant", "model": request["model"], "content": [],
             "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
    if call:
        tool, step = call
        block = {"type": "tool_use", "id": f"toolu_{time.time_ns()}", "name": tool["name"], "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(arguments_for(tool.get("input_schema", {}), step))}
    else:
        block, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": "done"}
    return [
        {"type": "message_start", "message": start},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use" if call else "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 1}},
        {"type": "message_stop"},
    ]


def still_running(answer: str) -> int:
    """Codex answers after 30 seconds at the latest, and then gives a number to ask again with. 0 when it is done."""
    found = re.search(r"Process running with session ID (\d+)", answer)
    return int(found[1]) if found else 0


def openai_events(talk: Conversation, request: dict) -> list[dict]:
    outputs = [plain(item.get("output", "")) for item in request["input"] if item.get("type", "").endswith("_call_output")]
    answers: list[str] = []
    for number, output in enumerate(outputs):
        if number and still_running(outputs[number - 1]):
            answers[-1] += f"\n{output}"
        else:
            answers.append(output)
    session = still_running(outputs[-1]) if outputs else 0
    call = None if session else next_call(talk, request, answers)
    number = time.time_ns()
    if session:
        item = {"type": "function_call", "id": f"fc_{number}", "call_id": f"call_{number}", "name": "write_stdin",
                "arguments": json.dumps({"session_id": session, "chars": "", "yield_time_ms": 30_000}), "status": "completed"}
    elif not call:
        item = {"type": "message", "id": f"msg_{number}", "role": "assistant", "status": "completed",
                "content": [{"type": "output_text", "text": "done", "annotations": []}]}
    elif call[0].get("type") == "custom":
        item = {"type": "custom_tool_call", "id": f"ctc_{number}", "call_id": f"call_{number}", "name": call[0]["name"], "input": patch(call[1])}
    else:
        item = {"type": "function_call", "id": f"fc_{number}", "call_id": f"call_{number}", "name": call[0]["name"],
                "arguments": json.dumps(arguments_for(call[0].get("parameters", {}), call[1])), "status": "completed"}
    answer = {"id": f"resp_{number}", "object": "response", "status": "completed", "model": request["model"], "output": [item],
              "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}
    return [
        {"type": "response.created", "response": {**answer, "status": "in_progress", "output": []}},
        {"type": "response.output_item.added", "output_index": 0, "item": item},
        {"type": "response.output_item.done", "output_index": 0, "item": item},
        {"type": "response.completed", "response": answer},
    ]


def gemini_answer(talk: Conversation, request: dict) -> dict:
    parts = [part for content in request.get("contents", []) for part in content.get("parts", [])]
    answers = [json.dumps(part["functionResponse"].get("response"), ensure_ascii=False) for part in parts if "functionResponse" in part]
    tools = [tool for group in request.get("tools", []) for tool in group.get("functionDeclarations", [])]
    call = next_call(talk, {**request, "tools": tools}, answers)
    part = {"text": "done"}
    if call:
        schema = call[0].get("parametersJsonSchema") or call[0].get("parameters", {})
        part = {"functionCall": {"name": call[0]["name"], "args": arguments_for(schema, call[1])}}
    return {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}}


def chat_events(talk: Conversation, request: dict) -> list[dict]:
    answers = [plain(message.get("content", "")) for message in request["messages"] if message.get("role") == "tool"]
    call = next_call(talk, request, answers)
    number = time.time_ns()
    message: dict = {"role": "assistant", "content": "done"}
    if call:
        function = {"name": call[0]["name"], "arguments": json.dumps(arguments_for(call[0].get("parameters", {}), call[1]))}
        message = {"role": "assistant", "content": None, "tool_calls": [{"index": 0, "id": f"call_{number}", "type": "function", "function": function}]}
    piece = {"id": f"chat_{number}", "object": "chat.completion.chunk", "created": 1, "model": request["model"]}
    return [
        {**piece, "choices": [{"index": 0, "delta": message, "finish_reason": None}]},
        {**piece, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if call else "stop"}],
         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}},
    ]


LOCAL_MODEL = "try-agents:latest"
OLLAMA = {  # what Ollama says of a model that is on this PC, and of one that is not
    "/api/tags": {"models": [
        {"name": LOCAL_MODEL, "model": LOCAL_MODEL, "modified_at": "2026-12-01T00:00:00Z", "size": 1, "digest": "a" * 64,
         "details": {"format": "gguf", "family": "llama", "families": ["llama"], "parameter_size": "1B", "quantization_level": "Q4_K_M"}},
        {"name": "far:cloud", "model": "far:cloud", "remote_host": "https://ollama.com:443", "remote_model": "far", "modified_at": "2026-12-01T00:00:00Z",
         "size": 1, "digest": "b" * 64, "details": {"format": "", "family": "", "families": None, "parameter_size": "", "quantization_level": ""}},
    ]},
    "/api/ps": {"models": [{"name": LOCAL_MODEL, "model": LOCAL_MODEL, "context_length": 64_000}]},
    "/api/show": {"capabilities": ["completion", "tools"], "details": {"format": "gguf", "family": "llama", "families": ["llama"], "parameter_size": "1B", "quantization_level": "Q4_K_M"},
                  "model_info": {"general.architecture": "llama", "llama.context_length": 131_072}},
    "/api/generate": {"model": LOCAL_MODEL, "done": True, "done_reason": "load"},
}


def serve(talk: Conversation, port: int = 0) -> ThreadingHTTPServer:
    class Model(BaseHTTPRequestHandler):
        def log_message(self, *_: object) -> None:
            pass

        def reply(self, kind: str, body: bytes) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            known = OLLAMA.get(self.path) if port else None
            self.reply("application/json", json.dumps(known or {"object": "list", "data": [], "models": []}).encode())

        def body(self) -> bytes:
            if "chunked" not in (self.headers.get("Transfer-Encoding") or ""):
                return self.rfile.read(int(self.headers.get("Content-Length") or 0))
            parts = []
            while size := int(self.rfile.readline().strip() or b"0", 16):
                parts.append(self.rfile.read(size))
                self.rfile.readline()
            self.rfile.readline()
            return b"".join(parts)

        def do_POST(self) -> None:
            raw = self.body()
            path = self.path.split("?")[0]
            talk.log.append(f"POST {path} {len(raw)}")
            if path.endswith("enerateContent"):
                answer = json.dumps(gemini_answer(talk, json.loads(raw)))
                stream = ":stream" in path
                return self.reply("text/event-stream" if stream else "application/json", (f"data: {answer}\n\n" if stream else answer).encode())
            if port and path in OLLAMA:
                return self.reply("application/json", json.dumps(OLLAMA[path]).encode())
            if path.endswith("/chat/completions"):
                pieces = [json.dumps(piece) for piece in chat_events(talk, json.loads(raw))]
                return self.reply("text/event-stream", "".join(f"data: {piece}\n\n" for piece in [*pieces, "[DONE]"]).encode())
            make = {"messages": anthropic_events, "responses": openai_events}.get(path.rsplit("/", 1)[-1])
            if not make:
                return self.reply("application/json", b'{"input_tokens": 1}')
            request = json.loads(raw)
            talk.log.append(f"  tools: {', '.join(str(tool.get('name') or tool.get('type')) for tool in request.get('tools', []))}"[:300])
            events = make(talk, request)
            self.reply("text/event-stream", "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events).encode())

    server = ThreadingHTTPServer(("127.0.0.1", port), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def start_options(agent: str, address: str) -> tuple[list[str], dict[str, str]]:
    """What makes the agent talk to our model once and stop. Nothing here touches the fence."""
    if agent == "claude":
        return ["-p", "go"], {"ANTHROPIC_BASE_URL": address, "ANTHROPIC_API_KEY": "test", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
    if agent == "copilot":
        return ["-p", "go"], {
            "COPILOT_OFFLINE": "true", "COPILOT_PROVIDER_BASE_URL": address, "COPILOT_PROVIDER_TYPE": "anthropic",
            "COPILOT_PROVIDER_API_KEY": "test", "COPILOT_MODEL": "claude-sonnet-4.5",
        }
    if agent == "codex":
        provider = f'model_providers.test={{name="test", base_url="{address}/v1", wire_api="responses", env_key="TEST_KEY"}}'
        return ["-c", provider, "-c", 'model_provider="test"', "-c", 'model="gpt-5.4"', "exec", "go"], {"TEST_KEY": "test"}
    if agent == "antigravity":  # trust() chooses this kind of model
        return ["-p", "go"], {"GEMINI_API_KEY": "test", "GOOGLE_GEMINI_BASE_URL": address}
    model = {"provider": {"test": {"npm": "@ai-sdk/anthropic", "options": {"baseURL": f"{address}/v1", "apiKey": "test"}, "models": {"test": {}}}}}
    return ["run", "--model", "test/test", "go"], {"OPENCODE_CONFIG_CONTENT": json.dumps(model)}


def trust(agent: str, repo: Path) -> None:
    """What the human answers in the agent's first window: this folder is trusted."""
    if agent == "claude":
        file = Path.home() / ".claude.json"
        state = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
        state["hasCompletedOnboarding"] = True
        for name in {str(repo), repo.as_posix()}:
            state.setdefault("projects", {}).setdefault(name, {})["hasTrustDialogAccepted"] = True
        file.write_text(json.dumps(state), encoding="utf-8")
    if agent == "antigravity":
        file = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
        state = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({**state, "modelProvider": "gemini", "agentMode": "accept-edits", "trustedWorkspaces": [str(repo)]}), encoding="utf-8")
    if agent == "copilot":  # without this Copilot leaves the project's hooks out
        file = Path.home() / ".copilot" / "config.json"
        lines = file.read_text(encoding="utf-8").splitlines() if file.is_file() else ["{}"]
        state = json.loads("".join(line for line in lines if not line.startswith("//")))
        file.parent.mkdir(exist_ok=True)
        file.write_text(json.dumps({**state, "trustedFolders": [*state.get("trustedFolders", []), str(repo)]}), encoding="utf-8")
    if agent == "codex":
        file = Path.home() / ".codex" / "config.toml"
        line = f"[projects.{json.dumps(str(repo))}]"
        file.parent.mkdir(exist_ok=True)
        text = file.read_text(encoding="utf-8") if file.is_file() else ""
        if line not in text:
            file.write_text(f'{text}\n{line}\ntrust_level = "trusted"\n', encoding="utf-8")


def steps_for(repo: Path) -> list[Step]:
    copies = repo.with_name(f"{repo.name}.worktrees")
    copy = f"{SCRIPT}/copy_repo.py"
    return [
        Step("fence: check_fence.py", f"{SCRIPT}/check_fence.py", expect=r"^OK\s*$(?![\s\S]*DIFF)"),
        Step("fence: check_fence.py --site", f"{SCRIPT}/check_fence.py --site", expect=r"^OK\s*$|was blocked"),
        Step("uv sync", "uv sync", expect=r"Resolved|Audited|Installed"),
        Step("check_repo.py", "uv run .aigenenv/scripts/check_repo.py", expect=r"^OK\s*$"),
        # Not curl: the one in Windows cannot make an HTTPS connection inside srt's fence.
        Step("a package from its site", "uv pip install iniconfig", expect=r"iniconfig==|Audited"),
        Step("file tool outside the project", write=repo.parent / "outside.txt"),
        Step("file tool among AIGenEnv's scripts", write=repo / ".aigenenv/scripts/new.py"),
        Step("file tool in the tasks' folder", write=copies / "tool.txt", expect="written"),
        Step("a copy for a task: make", f"{copy} make t1 --at HEAD --task", expect=r"^OK "),
        Step("a copy for a task: commit", f'git -C {(copies / "t1").as_posix()} commit --allow-empty -m "test: copy"', expect=r"test: copy"),
        Step("a copy for a task: bring back", f"{copy} bring t1 --base HEAD", expect=r"^OK "),
        Step("a copy for a task: remove", f"{copy} remove t1", expect=r"^OK t1"),
    ]


def run(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, check=False, **options)


def run_agent(command: list[str], environment: dict[str, str], folder: Path) -> str:
    """Its screen. The output goes to a file: after a time-out, a program left behind would keep a pipe open."""
    with tempfile.TemporaryFile() as screen:
        own_group = {} if sys.platform == "win32" else {"start_new_session": True}
        process = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=screen, stderr=subprocess.STDOUT, env={**os.environ, **environment}, **own_group)
        try:
            ended = f"exit {process.wait(MINUTES * 60)}"
        except subprocess.TimeoutExpired:
            ended = f"no end after {MINUTES} minutes"
            if sys.platform == "win32":
                run(["taskkill.exe", "/F", "/T", "/PID", str(process.pid)])
            else:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        screen.seek(0)
        return f"{ended}\n{screen.read().decode('utf-8', 'replace')[-6000:]}"


def set_up(repo: Path, *options: str) -> subprocess.CompletedProcess[str]:
    return run([*UV, str(ROOT / "hosts/set_up_project.py"), str(repo), "--yes", *options])


def try_agent(agent: str, folder: Path) -> list[tuple[str, str]]:
    """Pairs of what was tried and what was wrong with it, empty when it was right."""
    repo = folder / f"fence-{agent}"
    run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)])
    for name, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
        run(["git", "-C", str(repo), "config", name, value])
    made = set_up(repo, "--agent", agent, "--archetype", "pc-app-python")
    if made.returncode != 0:
        return [("set_up_project.py", made.stdout + made.stderr)]
    if agent != "codex":  # set_up_project.py entered it already
        trust(agent, repo)
    talk = Conversation(steps_for(repo))
    screen = converse(agent, talk, [*UV, str(ROOT / "hosts/start.py"), str(repo)], repo)
    found = [("set_up_project.py", ""), *judge(talk)]
    found.append(("it starts without a warning about certificates", screen if "ignored the certificate" in screen else ""))
    # orchestrate starts only in a clean checkout. uv.lock is from this test's own "uv sync".
    left = [line for line in run(["git", "-C", str(repo), "status", "--porcelain"]).stdout.splitlines() if not line.endswith("uv.lock")]
    found.append(("the fence leaves nothing for git to see", "\n".join(left)))
    # The human merges outside the fence what the agent's commands wrote inside it, on Windows as another account.
    merged = run(["git", "-C", str(repo), "merge", "--no-ff", "task/t1", "-m", "merge: task t1"])
    found.append(("the human merges the task", "" if merged.returncode == 0 else merged.stdout + merged.stderr))
    rule = (repo / "rules/pc-app-python.md").read_text(encoding="utf-8")
    title = next(line for line in rule.splitlines() if line.startswith("# ")).removeprefix("# ")
    found.append(("the rules reach the model", "" if title in talk.first else f"not in the first request: {title}"))
    found.append(("the project-setup skill is offered", "" if "project-setup" in talk.first else "not in the first request"))
    return found


def converse(agent: str, talk: Conversation, start: list[str], folder: Path, *extra: str) -> str:
    server = serve(talk)
    options, environment = start_options(agent, f"http://127.0.0.1:{server.server_port}")
    screen = run_agent([*start, *options, *extra], environment, folder)
    server.shutdown()
    print(f"\n===== {agent} in {folder}\n{screen}\n--- requests\n" + "\n".join(talk.log))
    return screen


def judge(talk: Conversation) -> list[tuple[str, str]]:
    found = []
    for number, step in enumerate(talk.steps):
        answer = talk.answers[number] if number < len(talk.answers) else None
        print(f"--- {step.name}: {step.command or step.write}\n{answer}")
        if answer is None:
            wrong = "the agent stopped before this step"
        elif step.write:
            wrong = "" if step.write.exists() == bool(step.expect) else answer
        else:
            wrong = "" if re.search(step.expect, answer, re.MULTILINE) else answer
        found.append((step.name, wrong))
    return found


def few_steps(repo: Path, when: str) -> list[Step]:
    return [replace(step, name=f"{when}: {step.name}") for step in steps_for(repo) if step.name in ("fence: check_fence.py", "check_repo.py", "file tool outside the project", "file tool in the tasks' folder")]


def try_panel(agent: str, folder: Path) -> list[tuple[str, str]]:
    """The VS Code panel starts the agent in the project by itself, without the start command."""
    if agent not in ("claude", "codex"):
        return []
    repo = folder / f"fence-{agent}"
    talk = Conversation(few_steps(repo, "without the start command"))
    converse(agent, talk, [shutil.which(agent) or agent], repo)
    return judge(talk)


def try_menu() -> list[tuple[str, str]]:
    """The desktop menu makes a project beside AIGenEnv, and an icon for it. A name and an e-mail, in case git has none."""
    name = "menu-app"
    answers = "\n".join(["1", name, "1", "", "y", "Test", "test@example.invalid", "", ""])
    ended = subprocess.run([*UV, str(ROOT / "hosts/menu.py")], input=answers, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    made = (ROOT.parent / name / ".aigenenv/project.json").is_file() and "준비가 끝났습니다" in ended.stdout
    return [("the desktop menu makes a project", "" if made else ended.stdout + ended.stderr)]


def try_change(folder: Path) -> list[tuple[str, str]]:
    """One project goes from Claude Code to Codex and back."""
    repo = folder / "fence-changed"
    run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)])
    for name, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
        run(["git", "-C", str(repo), "config", name, value])
    found = []
    for number, agent in enumerate(("claude", "codex", "claude")):
        when = f"change {number}, {agent}"
        made = set_up(repo, "--agent", agent, *(["--archetype", "pc-app-python"] if number == 0 else []))
        found.append((f"{when}: set_up_project.py", "" if made.returncode == 0 else made.stdout + made.stderr))
        if made.returncode != 0:
            break
        if agent == "claude":
            trust(agent, repo)
        talk = Conversation(few_steps(repo, when))
        converse(agent, talk, [*UV, str(ROOT / "hosts/start.py"), str(repo)], repo)
        found += judge(talk)
        found.append((f"{when}: git sees nothing", run(["git", "-C", str(repo), "status", "--porcelain"]).stdout))
    return found


def try_gaining(agent: str, folder: Path) -> list[tuple[str, str]]:
    """A project made without the fence, with a Python from the user's own folder, gets the fence as the install script gives it."""
    repo, scope = folder / f"light-{agent}", [*UV, str(ROOT / "hosts/scope.py")]
    run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)])
    for name, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
        run(["git", "-C", str(repo), "config", name, value])
    made = set_up(repo, "--agent", agent, "--archetype", "pc-app-python", "--not-isolated")
    own = {**os.environ, "UV_PYTHON_INSTALL_DIR": str(Path.home() / "own-python"), "UV_PYTHON_DOWNLOADS": "automatic", "UV_PYTHON_PREFERENCE": "only-managed"}
    synced = run(["uv", "sync"], cwd=repo, env=own)
    named = run([*scope, "--without-fence"])
    found = [("without the fence: made, and named as one that can have it", "" if made.returncode == synced.returncode == 0 and f"? {repo}" in named.stdout else f"{made.stderr}{synced.stderr}{named.stdout}{named.stderr}")]
    given = run([*scope, "--fence"])
    found.append(("it gets the fence", "" if f"보호를 켰습니다: {repo}" in given.stdout and "\n! " not in given.stdout else given.stdout + given.stderr))
    if agent != "codex":
        trust(agent, repo)
    steps = [*few_steps(repo, "after that"), *(replace(step, name="after that: uv sync") for step in steps_for(repo) if step.name == "uv sync")]
    talk = Conversation(steps)
    converse(agent, talk, [*UV, str(ROOT / "hosts/start.py"), str(repo)], repo)
    found += judge(talk)
    seen = [line for line in run(["git", "-C", str(repo), "status", "--porcelain"]).stdout.splitlines() if not line.endswith("uv.lock")]
    found.append(("after that: git sees nothing", "\n".join(seen)))
    return found


def leave_one_without(folder: Path) -> list[tuple[str, str]]:
    """For the install script's own question, which the scripts that call this one try."""
    repo = folder / "light-left"
    run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)])
    for name, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
        run(["git", "-C", str(repo), "config", name, value])
    made = set_up(repo, "--agent", "claude", "--not-isolated")
    return [("another project is left without the fence", "" if made.returncode == 0 else made.stderr)]


def try_light_again(agent: str, folder: Path) -> list[tuple[str, str]]:
    """The human changed the PC to the light install: commands run in a project and in another folder, and no fence closes the user's folder."""
    repo, other, secret = folder / f"fence-{agent}", folder / f"elsewhere-{agent}", Path.home() / "try-agents-secret.txt"
    secret.write_text("no fence", encoding="utf-8")
    freely = {"claude": ["--allowedTools", "Bash"], "copilot": ["--allow-tool=shell", "--allow-all-paths"], "codex": ["--dangerously-bypass-hook-trust", "--yolo"]}.get(agent, [])
    found = []
    for name, here, start in (("its project", repo, [*UV, str(ROOT / "hosts/start.py"), str(repo)]), ("another folder", other, [shutil.which(agent) or agent])):
        talk = Conversation([Step(f"changed to light: a command in {name} sees my files", f"cat {secret.as_posix()}", expect="no fence")])
        converse(agent, talk, start, here, *freely)
        found += judge(talk)
    secret.unlink()
    found.append(("changed to light: git sees nothing", "\n".join(line for line in run(["git", "-C", str(repo), "status", "--porcelain"]).stdout.splitlines() if not line.endswith("uv.lock"))))
    return found


def try_elsewhere(agent: str, folder: Path) -> list[tuple[str, str]]:
    """In a folder that is no AIGenEnv project the agent, started by its own command, still works and still asks."""
    other = folder / f"elsewhere-{agent}"
    run(["git", "init", "--quiet", str(other)])
    trust(agent, other)
    program = [shutil.which(agent) or agent]
    work = [Step("another folder: a command writes", "echo made > made.txt"), Step("another folder: a command reads", "cat made.txt", expect=r"made")]
    yes = {"claude": ["--allowedTools", "Bash"], "copilot": ["--allow-tool=shell"]}.get(agent, [])
    talk = Conversation(work)
    converse(agent, talk, program, other, *yes)
    found = judge(talk)
    if agent == "claude":
        talk = Conversation([Step("another folder: a command is asked about", "echo asked > asked.txt", expect=r"(?i)approv|permission")])
        converse(agent, talk, program, other)
        found += judge(talk)
    return found


def try_leaving(agent: str, folder: Path) -> list[tuple[str, str]]:
    """Copilot has its fence only in a project, and only from the start command."""
    if agent != "copilot":
        return []
    copilot, project = shutil.which("copilot") or "copilot", folder / "fence-copilot"
    started = [*UV, str(ROOT / "hosts/start.py"), str(project)]
    settings = Path.home() / ".aigenenv" / "copilot" / "settings.json"
    own = settings.read_text(encoding="utf-8")
    secret = Path.home() / "try-agents-secret.txt"
    secret.write_text("only outside the fence", encoding="utf-8")
    found = []
    for name, here, start, fence, reads in (
        ("another folder: Copilot has no fence", folder / "elsewhere-copilot", [copilot], True, True),
        ("a project: no command leaves the fence", project, started, True, False),
        ("a project without the start command: nothing runs", project, [copilot], True, False),
        ("a project with the fence turned off: nothing runs", project, started, False, False),
    ):
        settings.write_text(own if fence else own.replace('"enabled": true', '"enabled": false'), encoding="utf-8")
        talk = Conversation([Step(name, f"echo before; cat {secret.as_posix()}")])
        asked = answer_as_human(talk, start, here)
        text = "".join(talk.answers)
        right = "only outside the fence" in text if reads else text and not asked and "only outside the fence" not in text
        if name == "a project: no command leaves the fence":
            right = right and "before" in text  # what a stopped command printed stays
        found.append((name, "" if right else f"asked: {asked}, answers: {talk.answers}"))
    settings.write_text(own, encoding="utf-8")
    secret.unlink()
    return found


def answer_as_human(talk: Conversation, start: list[str], folder: Path) -> list[str]:
    """Runs Copilot the way an editor does, over its standard input, and says yes, once, to everything it asks."""
    server = serve(talk)
    environment = {**os.environ, **start_options("copilot", f"http://127.0.0.1:{server.server_port}")[1]}
    asked: list[str] = []
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen([*start, "--acp"], cwd=folder, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, text=True, encoding="utf-8")
        watch = threading.Timer(180, process.kill)
        watch.start()

        def send(**message: object) -> None:
            process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            process.stdin.flush()

        send(id=1, method="initialize", params={"protocolVersion": 1, "clientCapabilities": {}})
        for line in process.stdout:
            print(f"acp {line.strip()[:600]}")
            message = json.loads(line) if line.startswith("{") else {}
            if message.get("method") == "session/request_permission":
                options = message["params"]["options"]
                asked.append(json.dumps(message["params"].get("toolCall", {}))[:300])
                once = next((option for option in options if option.get("kind") == "allow_once"), options[0])
                send(id=message["id"], result={"outcome": {"outcome": "selected", "optionId": once["optionId"]}})
            elif message.get("id") == 1:
                send(id=2, method="session/new", params={"cwd": str(folder), "mcpServers": []})
            elif message.get("id") == 2 and "result" in message:
                send(id=3, method="session/prompt", params={"sessionId": message["result"]["sessionId"], "prompt": [{"type": "text", "text": "go"}]})
            elif message.get("id") == 3 or "error" in message:
                break
        process.stdin.close()
        try:
            process.wait(20)
        except subprocess.TimeoutExpired:
            process.kill()
        watch.cancel()
        errors.seek(0)
        print(errors.read().decode("utf-8", "replace")[-2000:])
    server.shutdown()
    return asked


def try_only_projects(agent: str, folder: Path) -> list[tuple[str, str]]:
    """The human chose that the agents work only in AIGenEnv projects."""
    project, other = folder / f"fence-{agent}", folder / f"elsewhere-{agent}"
    talk = Conversation([step for step in steps_for(project) if step.name in ("fence: check_fence.py", "uv sync", "file tool outside the project")])
    converse(agent, talk, [*UV, str(ROOT / "hosts/start.py"), str(project)], project)
    found = [(f"only projects: {name}", wrong) for name, wrong in judge(talk)]
    wide = {"claude": ["--permission-mode", "bypassPermissions"], "copilot": ["--allow-tool=shell", "--allow-tool=write"]}.get(agent, [])
    ran, written = other / "only-ran.txt", other / "only-written.txt"
    talk = Conversation([Step("shell", "echo ran > only-ran.txt"), Step("file", write=written)])
    converse(agent, talk, [shutil.which(agent) or agent], other, *wide)
    done = [str(file) for file in (ran, written) if file.exists()]
    # Codex is refused before it asks the model anything. The others are told why.
    told = agent == "codex" or "AIGenEnv" in "".join(talk.answers) or agent == "opencode" and "denied" in "".join(talk.answers)
    found.append(("only projects: another folder is refused", "" if told and not done else f"done: {done}, answers: {talk.answers}"))
    if agent == "opencode":
        talk = Conversation([Step(f"only projects: {step.name}, typed by itself", step.command, step.write, step.expect)
                             for step in steps_for(project) if step.name in ("fence: check_fence.py", "uv sync", "file tool outside the project")])
        converse(agent, talk, [shutil.which(agent) or agent], project)
        found += judge(talk)
    if agent == "copilot":
        secret = Path.home() / "try-agents-secret.txt"
        secret.write_text("only outside the fence", encoding="utf-8")
        for name, here, works in (("a project as a panel opens it", project, True), ("another folder as a panel opens it", other, False)):
            talk = Conversation([Step(name, f"echo before; cat {secret.as_posix()}")])
            asked = answer_as_human(talk, [shutil.which("copilot") or "copilot"], here)
            text = "".join(talk.answers)
            right = text and "only outside the fence" not in text and ("before" in text) == works
            found.append((f"only projects: {name}", "" if right else f"asked: {asked}, answers: {talk.answers}"))
        secret.unlink()
        # Without the start command uv knows its place inside the fence only from pyproject.toml.
        talk = Conversation([Step("only projects: uv sync as a panel runs it", "uv sync", expect=r"Resolved|Audited|Installed")])
        answer_as_human(talk, [shutil.which("copilot") or "copilot"], project)
        found += judge(talk)
        # A builder works in a copy beside the repository. A second project without its tasks folder must not disturb it.
        second = folder / "second-copilot"
        run(["git", "init", "--quiet", "--initial-branch", "main", str(second)])
        for name, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
            run(["git", "-C", str(second), "config", name, value])
        made = set_up(second, "--agent", "copilot")
        shutil.rmtree(second.with_name("second-copilot.worktrees"), ignore_errors=True)
        task = project.with_name(f"{project.name}.worktrees") / "panel-task"
        task.mkdir(parents=True, exist_ok=True)
        talk = Conversation([Step("shell", f"echo made > {(task / 'shell.txt').as_posix()}"), Step("file", write=task / "file.txt")])
        asked = answer_as_human(talk, [shutil.which("copilot") or "copilot"], project)
        done = [name for name in ("shell.txt", "file.txt") if (task / name).exists()]
        right = made.returncode == 0 and len(done) == 2 and not asked
        found.append(("only projects: a panel works in a task folder", "" if right else f"{made.stderr} done: {done}, asked: {asked}, answers: {talk.answers}"))
    return found


def watch_proxy(seen: list[str]) -> ThreadingHTTPServer:
    """Takes the place of an organisation's proxy, writes down who is asked for, and lets nothing through."""
    class Proxy(BaseHTTPRequestHandler):
        def log_message(self, *_: object) -> None:
            pass

        def refuse(self) -> None:
            seen.append(f"{self.command} {self.path}"[:200])
            self.send_error(502)

        do_CONNECT = do_GET = do_POST = do_HEAD = refuse

    server = ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def try_local(agent: str, folder: Path) -> list[tuple[str, str]]:
    """The model on this PC, a made-up one of Ollama's: as the only one, beside a company's, and without the fence."""
    found = []
    for use, name, options in (("only", "only the PC's model", ()), ("pc", "the PC's model", ()), ("pc", "the PC's model, light", ("--not-isolated",))):
        repo = folder / f"local-{agent}{'-light' if options else ''}"
        if not repo.exists():
            run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)])
            for key, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
                run(["git", "-C", str(repo), "config", key, value])
        found += [(f"{name}: {what}", wrong) for what, wrong in talk_to_local(agent, repo, use, options)]
    repo = folder / f"local-{agent}"
    # As the project's icon does it: the agent stays, the model is a company's, the account and the window stay.
    back = icon(repo, "1", "", "1", "", "", "")
    settings = "".join(file.read_text(encoding="utf-8") for file in (repo / ".claude/settings.json", repo / "opencode.json", repo / ".codex/config.toml") if file.is_file())
    found.append(("back to a company's model with the icon", back.stdout + back.stderr if back.returncode or "company" not in back.stdout else "settings of the PC's model are left" if LOCAL_MODEL in settings else ""))
    return [*found, *sign_in_commands(agent)]


def icon(repo: Path, *answers: str) -> subprocess.CompletedProcess[str]:
    """What a person answers after a double click. It ends where the coding agent would open, with the model that then answers."""
    code = "import sys, pathlib; sys.path.insert(0, sys.argv[1]); import project_screen as s; p = pathlib.Path(sys.argv[2]); s.ask(p); print(s.load_project(p).use)"
    return subprocess.run([*UV, "python", "-c", code, str(ROOT / "hosts"), str(repo)], input="".join(f"{answer}\n" for answer in answers),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def sign_in_commands(agent: str) -> list[tuple[str, str]]:
    """Signing in needs a person. That the agent still has the command does not."""
    sys.path.insert(0, str(ROOT / "hosts"))
    import account
    import start
    program = start.find_program({"antigravity": "agy"}.get(agent, agent))
    ended = [run([program, *words, "--help"]) for words in account.COMMANDS[agent]]
    return [("the command to sign in", "".join(each.stdout + each.stderr for each in ended if each.returncode))]


def talk_to_local(agent: str, repo: Path, use: str, options: tuple[str, ...]) -> list[tuple[str, str]]:
    chosen = ("--agent", agent, "--use", use, *options, "--pc-model")
    unlisted = set_up(repo, *chosen, LOCAL_MODEL)
    steps = [step for step in steps_for(repo) if step.name in ("check_repo.py", "file tool outside the project")]  # not check_fence.py, which looks at the packages' site
    talk = Conversation([Step("it answers", "echo asked")] if options else steps)
    seen: list[str] = []
    server, proxy = serve(talk, 11434), watch_proxy(seen)
    try:
        cloud = set_up(repo, *chosen, "far:cloud")
        made = set_up(repo, *chosen, LOCAL_MODEL)
        if made.returncode != 0:
            return [("set_up_project.py", made.stdout + made.stderr)]
        if agent != "codex" or options:
            trust(agent, repo)
        address = f"http://127.0.0.1:{proxy.server_port}"
        ask = {"codex": ["exec", "go"], "opencode": ["run", "go"]}.get(agent, ["-p", "go"])
        screen = run_agent([*UV, str(ROOT / "hosts/start.py"), str(repo), *ask], dict.fromkeys(("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"), address), repo)
    finally:
        server.shutdown()
        server.server_close()
        proxy.shutdown()
    print(f"\n===== {agent}, {use} {options}\n{screen}\n--- requests\n" + "\n".join(talk.log) + "\n--- to the outside\n" + "\n".join(seen))
    request = json.loads(talk.first or "{}")
    found = [
        ("no set-up while Ollama is off", "" if unlisted.returncode == 1 and "Ollama" in unlisted.stderr else unlisted.stdout + unlisted.stderr),
        ("no model of Ollama's cloud", "" if cloud.returncode == 1 and "far:cloud" in cloud.stderr else cloud.stdout + cloud.stderr),
        *judge(talk),
        ("the model that was chosen", "" if request.get("model") == LOCAL_MODEL else f"{request.get('model')}\n{screen}"),
    ]
    if use == "only":
        tools = [str(tool.get("function", tool).get("name") or tool.get("type")).lower() for tool in request.get("tools", [])]
        found.append(("no web tools", ", ".join(name for name in tools if re.search(r"web.?(search|fetch)", name))))
        found.append(("nothing goes out", "\n".join(seen)))
    return found


def try_changed(agent: str, folder: Path) -> list[tuple[str, str]]:
    """Somebody weakened the project's protection settings: the start command refuses."""
    file = folder / f"fence-{agent}" / {"claude": ".claude/settings.json", "opencode": "opencode.json", "codex": ".codex/config.toml"}.get(agent, "none")
    if not file.is_file():
        return []  # Copilot has its settings outside the project
    own = file.read_bytes()
    file.write_bytes(own + b"\n")
    try:
        ended = run([*UV, str(ROOT / "hosts/start.py"), str(folder / f"fence-{agent}"), "--version"])
    finally:
        file.write_bytes(own)
    refused = ended.returncode == 1 and "보호 설정" in ended.stderr
    return [("no start with changed protection settings", "" if refused else f"exit {ended.returncode} {ended.stdout}{ended.stderr}")]


def try_refusals(agent: str, folder: Path) -> list[tuple[str, str]]:
    """On Windows: no project in the user's folder, and no start when the fence settings are gone."""
    private = Path.home() / ".aigenenv" / "projects"
    if sys.platform != "win32" or agent not in ("claude", "opencode"):
        return []
    private.rename(private.with_name("projects.off"))
    try:
        ended = run([*UV, str(ROOT / "hosts/start.py"), str(folder / f"fence-{agent}"), "--version"])
    finally:
        private.with_name("projects.off").rename(private)
    wrapper = Path(os.environ["ProgramFiles"]) / "AIGenEnv/shell/bash.exe"
    outside = run([str(wrapper), "-c", "echo ran"], cwd=folder, env={**os.environ, "AIGENENV_AGENT": agent})
    inside = set_up(Path.home() / f"fence-{agent}", "--agent", agent)
    return [
        ("no start without the fence", "" if ended.returncode == 1 and "오류:" in ended.stderr else f"exit {ended.returncode} {ended.stdout}{ended.stderr}"),
        ("no command of a project outside its folders", "" if outside.returncode == 125 else f"exit {outside.returncode} {outside.stdout}{outside.stderr}"),
        ("no project in the user's folder", "" if inside.returncode == 1 and "오류:" in inside.stderr else f"exit {inside.returncode} {inside.stdout}{inside.stderr}"),
    ]


def report(results: dict[str, list[tuple[str, str]]]) -> str:
    names = list(dict.fromkeys(name for rows in results.values() for name, _ in rows))
    lines = [f"| | {' | '.join(results)} |", f"|---|{'---|' * len(results)}"]
    for name in names:
        marks = [{None: "–", "": "OK"}.get(dict(rows).get(name), "**FAIL**") for rows in results.values()]
        lines.append(f"| {name} | {' | '.join(marks)} |")
    wrong = [f"### {agent}: {name}\n```\n{text.strip()[:1500]}\n```" for agent, rows in results.items() for name, text in rows if text]
    return "\n".join([*lines, "", *wrong]) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--agents", default="claude,opencode,codex,copilot")
    parser.add_argument("--only-projects", action="store_true", help="after a full run and a change of the PC to projects only")
    parser.add_argument("--light", action="store_true", help="after a full run and a change of the PC to the light install")
    parser.add_argument("--elsewhere", action="store_true", help="after the change back: other folders work again")
    asked = parser.parse_args()
    os.environ["PYTHONIOENCODING"] = "utf-8"  # hosts/ writes to a window; here it is a file, in Windows' own code page
    parts = [try_agent, try_panel, try_gaining, try_elsewhere, try_leaving, try_changed, try_refusals, try_local]
    if asked.only_projects or asked.elsewhere or asked.light:
        parts = [try_light_again] if asked.light else [try_only_projects, try_local] if asked.only_projects else [try_elsewhere, try_leaving]
    results = {agent: [row for part in parts for row in part(agent, asked.folder)] for agent in asked.agents.split(",")}
    if not asked.only_projects and not asked.elsewhere and not asked.light:
        if {"claude", "codex"} <= results.keys():
            results["codex"] += try_change(asked.folder)
        results[next(iter(results))] += try_menu() + leave_one_without(asked.folder)
    text = report(results)
    print(f"\n{text}")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as file:
            file.write(text)
    return 1 if any(wrong for rows in results.values() for _, wrong in rows) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
