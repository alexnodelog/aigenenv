"""Antigravity CLI: which files a project gets, what goes in the user's own settings, how it starts."""

from pathlib import Path

import pc
from build_entry import antigravity_parts, rules_to_read
from definitions import Definition, frontmatter

NAME = "Antigravity CLI"
SKILLS = ".agents/skills"
MODEL_PER_FILE = False
GUARDED = [".agents/agents", ".agents/skills", ".agents/hooks.json", ".agents/fence.mjs"]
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
    fields["rules"] = [f"//{part}" for rule in project.rules for part in antigravity_parts(rule)]
    body = f"{definition.body.rstrip()}\n{rules_to_read(project.rules)}"
    return f".agents/agents/{definition.name}/agent.md", frontmatter(fields, body)


def files(project: pc.Project) -> dict[str, object]:
    if not project.isolated:
        return {}
    fence = Path(__file__).with_name("fence.mjs").read_text(encoding="utf-8")
    fence = fence.replace("__START_COMMAND_NEEDED__", "false" if pc.only_projects() else "true")
    return {".agents/hooks.json": HOOKS, ".agents/fence.mjs": fence}


def settings(project: pc.Project) -> dict:
    guarded = [str(project.repo / path) for path in [*GUARDED, *pc.own_paths(project), ".git/hooks", ".git/config"]]
    unreadable = [pc.PRIVATE, user_folder(), *([pc.HOME] if pc.WINDOWS else [])]
    # A commit in a task folder may write to the repository's .git, which the sandbox keeps read-only.
    # Its sandbox lets commands write to no folder that is not named here, the project's own included.
    writable = [project.repo, project.worktrees, project.repo / ".git"]
    return {
        "enableTerminalSandbox": True,
        "agentMode": "accept-edits",
        "toolPermission": "proceed-in-sandbox",
        "allowNonWorkspaceAccess": False,
        "permissions": {
            "allow": [f"read_file({pc.PROGRAMS})"] + [f"write_file({path})" for path in writable] + [f"read_url({site})" for site in project.sites],
            "deny": [f"read_file({path})" for path in unreadable] + [f"write_file({path})" for path in guarded],
        },
    }


def session_settings(project: pc.Project) -> Path:
    return project.private / "antigravity.json"


def private_files(project: pc.Project) -> dict[Path, object]:
    if project.isolated:
        return {session_settings(project): settings(project)}
    own = [path.removesuffix("/**") for path in pc.own_files(project, SKILLS, ".agents/agents/{}")]
    own += [part for rule in project.rules for part in antigravity_parts(rule)]
    return {session_settings(project): {"permissions": {"deny": [f"write_file({project.repo / path})" for path in own]}}}


def user_files(project: pc.Project) -> dict[Path, dict]:
    """Nothing where other folders are used too: there Antigravity stays as it was before AIGenEnv.

    On a PC where the agents work only in projects: the fence for a session without our start command, a plain `agy` and
    VS Code's panel with its other names, and the hook that refuses other folders. Antigravity has no place for a hook
    that only an administrator can change.
    """
    if not project.isolated:
        # Added to the file, which may hold hooks of the human's own.
        command = f'uv run --no-project "{(project.repo / pc.KEEP_FILES).as_posix()}" antigravity'  # a failure stops nothing here
        before = {"matcher": "run_command|write_file|edit_file", "hooks": [{"type": "command", "command": command, "timeout": 20}]}
        return {project.repo / ".agents" / "hooks.json": {"aigenenv-keep": {"PreToolUse": [before]}}}
    if not pc.only_projects():
        return {}
    ours = settings(project)
    panel = {
        "enableTerminalSandbox": True,
        "permissionPreset": "AGENT_PERMISSION_PRESET_REQUEST_REVIEW",
        "autoExecutionPolicy": "CASCADE_COMMANDS_AUTO_EXECUTION_PROCEED_IN_SANDBOX",
        "allowAgentAccessNonWorkspaceFiles": False,
        "globalPermissionGrants": ours["permissions"],
    }
    command = f'"{pc.node().as_posix()}" "{pc.ONLY_PROJECTS.as_posix()}" antigravity'
    return {
        user_folder() / "antigravity-cli" / "settings.json": ours,
        user_folder() / "config" / "config.json": {"userSettings": panel},
        user_folder() / "config" / "hooks.json": {
            "aigenenv-only-projects": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": command, "timeout": 30}]}]}
        },
    }


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    if not project.isolated:
        return ["agy", "--no-server", "--settings", str(session_settings(project)), "--add-dir", str(project.worktrees)], {}
    command = ["agy", "--no-server", "--sandbox", "--settings", str(session_settings(project)), "--add-dir", str(project.worktrees)]
    return command, {"AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
