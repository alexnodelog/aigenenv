"""OpenCode: which files a project gets, what goes in the user's own settings, how it starts."""

import json
import subprocess
from pathlib import Path

import local_model
import pc
from definitions import Definition

NAME = "OpenCode"
SKILLS = ".agents/skills"
MODEL_PER_FILE = True
GUARDED = ["opencode.json", ".opencode", ".agents/skills"]
ON_WINDOWS = ["opencode.json", ".opencode/", ".agents/skills/", ".claude/", ".codex/", ".github/agents/"]
KEEP = ".opencode/plugins/aigenenv-keep.js"
PLUGIN = ".opencode/plugins/aigenenv-fence.js"


def agent_file(definition: Definition, project: pc.Project) -> tuple[str, str]:
    # Only refusals: an "allow" here would come after the project's own refusals and undo them.
    refused = ["subagent"]
    if "Bash" not in definition.tools:
        refused.append("shell")
    if not definition.tools & {"Edit", "Write"}:
        refused.append("edit")
    if "Skill" not in definition.tools:
        refused.append("skill")
    lines = ["---", f"description: {definition.description}", "mode: subagent"]
    if definition.model:
        lines.append(f"model: {definition.model}")
    lines.append("permissions:")
    lines += [f'  - {{ action: {action}, resource: "*", effect: deny }}' for action in refused]
    return f".opencode/agents/{definition.name}.md", "\n".join([*lines, "---", "", definition.body])


def files(project: pc.Project) -> dict[str, object]:
    guarded = [*(f"{path}/**" if path != "opencode.json" else path for path in GUARDED), ".git/**",
               *pc.as_patterns(pc.own_paths(project))]
    tasks = {"action": "external_directory", "resource": f"{project.worktrees.as_posix()}/**", "effect": "allow"}
    ours: dict[str, object] = {
        "$schema": "https://opencode.ai/config.json",
        "instructions": [".aigenenv/entry.md", *project.rules],
    }
    if not project.isolated:
        own = [*pc.own_files(project, SKILLS, ".opencode/agents/{}*.md"), "opencode.json", KEEP]
        ours["permissions"] = [tasks, *({"action": "edit", "resource": path, "effect": "deny"} for path in own)]
        plugin = Path(__file__).with_name("keep.js").read_text(encoding="utf-8")
        return {"opencode.json": ours, KEEP: plugin.replace("__CHECK__", json.dumps(pc.keep_files(project)))}
    ours["permissions"] = [
        {"action": "external_directory", "resource": "*", "effect": "deny"},
        tasks,
        {"action": "shell", "resource": "*", "effect": "ask"},
        *({"action": "edit", "resource": path, "effect": "deny"} for path in guarded),
    ]
    if project.local:
        limit = {"context": local_model.CONTEXT, "output": local_model.OUTPUT}
        ours |= {
            "model": f"ollama/{project.local}", "enabled_providers": ["ollama"], "share": "disabled",
            "providers": {"ollama": {"settings": {"baseURL": f"{local_model.ADDRESS}/v1"}, "models": {project.local: {"limit": limit}}}},
        }
        ours["permissions"] += [{"action": action, "resource": "*", "effect": "deny"} for action in ("webfetch", "websearch")]
    if pc.WINDOWS:
        # Without this OpenCode tells the model the shell is PowerShell, and refuses the commands it then writes.
        ours["shell"] = str(pc.WRAPPER)
    fence = {
        "windows": pc.WINDOWS, "wrapper": str(pc.WRAPPER), "srt": str(pc.SRT),
        "settings": str(project.fence_settings), "log": str(pc.COMMAND_LOG),
    }
    plugin = Path(__file__).with_name("fence.js").read_text(encoding="utf-8")
    return {"opencode.json": ours, PLUGIN: plugin.replace("__FENCE__", json.dumps(fence))}


def private_files(project: pc.Project) -> dict[Path, object]:
    if not project.isolated:
        return {}
    return {project.fence_settings: pc.srt_settings(project, ON_WINDOWS if pc.WINDOWS else GUARDED, [])}


def user_files(project: pc.Project) -> dict[Path, dict]:
    return {}


def check_local(project: pc.Project, program: str, environment: dict[str, str]) -> None:
    """The human's own OpenCode settings can name companies that a project's cannot take away. So OpenCode itself is asked, and without
    --standalone it would leave a server running that later starts would use.
    """
    for _ in range(3):  # on a slow PC the list can come before the project's settings count
        try:
            listed = subprocess.run([program, "models", "--standalone"], cwd=project.repo, env={**environment, "AIGENENV_LISTS_MODELS": "1"},
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
        except subprocess.TimeoutExpired:
            raise pc.SetupError("OpenCode가 쓸 모델을 2분 안에 알려 주지 않아 시작하지 않았습니다. 창을 닫고 다시 열어 보세요.") from None
        models = listed.stdout.split()
        if f"ollama/{project.local}" in models and all(name.startswith("ollama/") for name in models):
            return
    raise pc.SetupError(
        "OpenCode가 이 PC의 로컬 모델만 쓰는 상태가 아니어서 시작하지 않았습니다.\n"
        f"내 OpenCode 설정에 다른 회사의 AI를 정한 줄(enabled_providers 등)이 있으면 지우세요: {pc.HOME / '.config' / 'opencode'}\n"
        f"지금 보이는 모델: {', '.join(models[:5]) or listed.stderr.strip()[-300:] or '없음'}")


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    # Its look for a new version is turned off by no project's settings, only by the human's own or by this.
    quiet = dict.fromkeys(("OPENCODE_DISABLE_MODELS_FETCH", "OPENCODE_DISABLE_AUTOUPDATE"), "1")
    return ["opencode", "--standalone"], quiet if project.local else {}
