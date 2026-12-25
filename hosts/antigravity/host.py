"""Antigravity CLI: which files a project gets, what goes in the user's own settings, how it starts."""

from pathlib import Path

import pc
from definitions import Definition, frontmatter

NAME = "Antigravity CLI"
SKILLS = ".agents/skills"
MODEL_PER_FILE = False
GUARDED = [".agents/agents", ".agents/skills", ".agents/hooks.json", ".agents/fence.mjs"]
RULES = ".agents/rules"  # filled by scripts/build_entry.py
HOOKS = {
    "aigenenv-fence": {
        "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "node fence.mjs", "timeout": 10}]}]
    }
}


def user_folder() -> Path:
    return pc.HOME / ".gemini"


def agent_file(definition: Definition, project: pc.Project) -> tuple[str, str]:
    # Without the list a subagent gets no write or command tool; a wrong name in it can stop the subagent.
    tools = ["read_file"]
    if definition.tools & {"Edit", "Write"}:
        tools += ["edit_file", "write_file"]
    if "Bash" in definition.tools:
        tools.append("run_command")
    fields: dict[str, object] = {"name": definition.name, "description": definition.description, "tools": [*tools, "send_message"]}
    # Its subagents get no rules unless the definition names the files. // is the repository's root.
    fields["rules"] = [f"//{RULES}/{Path(rule).name}" for rule in project.rules]
    return f".agents/agents/{definition.name}/agent.md", frontmatter(fields, definition.body)


def files(project: pc.Project) -> dict[str, object]:
    fence = Path(__file__).with_name("fence.mjs").read_text(encoding="utf-8")
    return {".agents/hooks.json": HOOKS, ".agents/fence.mjs": fence}


def settings(project: pc.Project) -> dict:
    guarded = [str(project.repo / path) for path in [*GUARDED, ".git/hooks", ".git/config"]]
    unreadable = [pc.PRIVATE, user_folder(), *([pc.HOME] if pc.WINDOWS else [])]
    # A commit in a task folder may write to the repository's .git, which the sandbox keeps read-only.
    writable = [project.worktrees, project.repo / ".git"]
    return {
        "enableTerminalSandbox": project.isolated,
        "agentMode": "accept-edits",
        "toolPermission": "proceed-in-sandbox" if project.isolated else "request-review",
        "allowNonWorkspaceAccess": False,
        "permissions": {
            "allow": [f"write_file({path})" for path in writable] + [f"read_url({site})" for site in project.sites],
            "deny": [f"read_file({path})" for path in unreadable] + [f"write_file({path})" for path in guarded],
        },
    }


def session_settings(project: pc.Project) -> Path:
    return project.private / "antigravity.json"


def private_files(project: pc.Project) -> dict[Path, object]:
    return {session_settings(project): settings(project)}


def user_files(project: pc.Project) -> dict[Path, dict]:
    """For a session opened without our start command: a plain `agy`, and the VS Code panel with its other names."""
    if not project.isolated:
        return {}
    ours = settings(project)
    panel = {
        "enableTerminalSandbox": True,
        "permissionPreset": "AGENT_PERMISSION_PRESET_REQUEST_REVIEW",
        "autoExecutionPolicy": "CASCADE_COMMANDS_AUTO_EXECUTION_PROCEED_IN_SANDBOX",
        "allowAgentAccessNonWorkspaceFiles": False,
        "globalPermissionGrants": ours["permissions"],
    }
    return {
        user_folder() / "antigravity-cli" / "settings.json": ours,
        user_folder() / "config" / "config.json": {"userSettings": panel},
    }


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    command = ["agy", "--no-server", "--settings", str(session_settings(project)), "--add-dir", str(project.worktrees)]
    if project.isolated:
        command.insert(2, "--sandbox")
    return command, {"AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
