"""Claude Code: which files a project gets, what goes in the user's own settings, how it starts."""

from pathlib import Path

import local_model
import pc
from definitions import Definition

NAME = "Claude Code"
SKILLS = ".claude/skills"
MODEL_PER_FILE = False
# Not .claude as a whole: srt on Linux cannot lay its rules inside a folder that is closed.
GUARDED = [".claude/settings.json", ".claude/settings.local.json", ".claude/agents", ".claude/skills"]
SRT_ON_WINDOWS = [*GUARDED, ".opencode/", ".codex/", ".github/agents/"]
APPROVE = Path(__file__).with_name("approve-fenced.mjs")


def user_folder() -> Path:
    return pc.HOME / ".claude"


QUIET = {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}


def agent_file(definition: Definition, project: pc.Project) -> tuple[str, str]:
    source = pc.AIGENENV / "agents" / f"{definition.name}.md"
    return f".claude/agents/{definition.name}.md", source.read_text(encoding="utf-8")


def local_environment(project: pc.Project) -> dict[str, str]:
    """In the project's settings for every start, and in the start command: a PC that never signed in asks for that before it reads them."""
    if not project.local:
        return {}
    others = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")  # the human's own would win over the address
    # A subagent's tier is one of these three names.
    names = ("ANTHROPIC_MODEL", *(f"ANTHROPIC_DEFAULT_{name}_MODEL" for name in ("OPUS", "SONNET", "HAIKU")))
    return {
        "ANTHROPIC_BASE_URL": local_model.ADDRESS, "ANTHROPIC_AUTH_TOKEN": "ollama", **dict.fromkeys(others, "0"), **dict.fromkeys(names, project.local),
        "CLAUDE_CODE_MAX_CONTEXT_TOKENS": str(local_model.CONTEXT),
        **(QUIET if project.only else {}),
    }


def environment(project: pc.Project) -> dict[str, str]:
    return {**pc.tool_environment(project), "AIGENENV_AGENT": "claude"}


def settings(project: pc.Project) -> dict[str, object]:
    guarded = [*GUARDED, *pc.own_paths(project), ".git/hooks", ".git/config"]
    folders = (".claude/agents", ".claude/skills", *pc.OWN_FOLDERS, ".git/hooks")
    protect = [f"Edit(./{path}/**)" if path in folders else f"Edit(./{path})" for path in guarded]
    permissions: dict[str, object] = {
        "defaultMode": "acceptEdits",
        "blockReadsOutsideWorkingDirectories": True,
        "blockWritesOutsideWorkingDirectories": True,
        "deny": ["Read(./.env)", *protect, *(["WebFetch", "WebSearch"] if project.only else [])],
    }
    ours: dict[str, object] = {
        "permissions": permissions,
        "disableAutoMode": "disable",
        "env": environment(project) | local_environment(project),
    }
    if pc.WINDOWS:
        permissions["allow"] = ["Bash"]
        ours["env"] |= {"CLAUDE_CODE_TMPDIR": str(project.temporary)}
    else:
        ours["sandbox"] = {
            "enabled": True,
            "failIfUnavailable": True,
            "autoAllowBashIfSandboxed": True,
            "allowUnsandboxedCommands": False,
            "filesystem": {
                # On macOS a folder closed here stays closed, the project in it too. There
                # blockReadsOutsideWorkingDirectories alone closes the home folder.
                **({} if pc.MACOS else {"denyRead": [str(pc.HOME)]}),
                "allowRead": [str(project.repo), str(project.worktrees)],
                "allowWrite": [str(project.worktrees)],
                "denyWrite": [str(project.repo / path) for path in guarded],
            },
        }
    return ours


def files(project: pc.Project) -> dict[str, object]:
    return {".claude/settings.json": settings(project)} if project.isolated else {}


def private_files(project: pc.Project) -> dict[Path, object]:
    if not (pc.WINDOWS and project.isolated):
        return {}
    snapshots = user_folder() / "shell-snapshots"
    return {project.fence_settings: pc.srt_settings(project, SRT_ON_WINDOWS, [snapshots])}


def windows_shell() -> dict[str, str]:
    """In the project's settings these apply only after the folder is trusted, and the real Git Bash runs until then."""
    return {"CLAUDE_CODE_GIT_BASH_PATH": str(pc.WRAPPER), "CLAUDE_CODE_USE_POWERSHELL_TOOL": "0"}


def user_files(project: pc.Project) -> dict[Path, dict]:
    if not project.isolated:
        # Into the human's own file for the project, which may hold permissions: ours are added, none is taken away.
        file = project.repo / ".claude" / "settings.local.json"
        ours = [f"Edit(./{path})" for path in pc.own_files(project, SKILLS, ".claude/agents/{}.md")]
        program, arguments = pc.keep_files(project)
        before = {"matcher": "Bash|PowerShell", "hooks": [{"type": "command", "command": program, "args": arguments, "timeout": 20}]}
        return {file: {
            "permissions": {"additionalDirectories": [str(project.worktrees)], "deny": ours},
            "hooks": {"PreToolUse": [before]}, "env": environment(project),
        }}
    ours: dict[str, object] = {}
    if pc.WINDOWS:
        ours["env"] = windows_shell()
        # With args there is no shell: a shell hook would itself run inside the fence, without its input.
        approve = {"type": "command", "command": str(pc.node()), "args": [str(APPROVE)]}
        ours["hooks"] = {"PermissionRequest": [{"matcher": "Bash", "hooks": [approve]}]}
    else:
        # strictAllowlist works only here, and then the project's own list of sites is not used.
        ours["sandbox"] = {
            "allowUnsandboxedCommands": False,
            "network": {"strictAllowlist": True, "allowedDomains": project.sites},
        }
    # The folder for the tasks' copies counts only from this file: Claude Code does not take a folder outside the
    # project from .claude/settings.json. The VS Code panel has nothing else, since it starts without our command.
    local = {"permissions": {"additionalDirectories": [str(project.worktrees)]}}
    return {user_folder() / "settings.json": ours, project.repo / ".claude" / "settings.local.json": local}


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    if not project.isolated:
        return ["claude"], local_environment(project)
    environment = {"DISABLE_AUTOUPDATER": "1", **local_environment(project)}
    if pc.WINDOWS:
        environment |= {**windows_shell(), "CLAUDE_CODE_TMPDIR": str(project.temporary)}
    return ["claude"], environment
