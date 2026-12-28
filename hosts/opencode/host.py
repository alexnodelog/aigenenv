"""OpenCode: which files a project gets, what goes in the user's own settings, how it starts."""

import json
from pathlib import Path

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


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    return ["opencode", "--standalone"], {}
