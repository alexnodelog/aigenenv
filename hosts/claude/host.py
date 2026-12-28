"""Claude Code: which files a project gets, what goes in the user's own settings, how it starts."""

from pathlib import Path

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


def agent_file(definition: Definition, project: pc.Project) -> tuple[str, str]:
    source = pc.AIGENENV / "agents" / f"{definition.name}.md"
    return f".claude/agents/{definition.name}.md", source.read_text(encoding="utf-8")


def settings(project: pc.Project) -> dict[str, object]:
    guarded = [*GUARDED, ".git/hooks", ".git/config"]
    folders = (".claude/agents", ".claude/skills", ".git/hooks")
    protect = [f"Edit(./{path}/**)" if path in folders else f"Edit(./{path})" for path in guarded]
    permissions: dict[str, object] = {
        "defaultMode": "acceptEdits" if project.isolated else "default",
        "blockReadsOutsideWorkingDirectories": True,
        "blockWritesOutsideWorkingDirectories": True,
        "deny": ["Read(./.env)", *protect],
    }
    ours: dict[str, object] = {
        "permissions": permissions,
        "disableAutoMode": "disable",
        "env": {**pc.tool_environment(project), "AIGENENV_AGENT": "claude"},
    }
    if not project.isolated:
        permissions["ask"] = ["Bash"]
    elif pc.WINDOWS:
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
    return {".claude/settings.json": settings(project)}


def private_files(project: pc.Project) -> dict[Path, object]:
    if not (pc.WINDOWS and project.isolated):
        return {}
    snapshots = user_folder() / "shell-snapshots"
    return {project.fence_settings: pc.srt_settings(project, SRT_ON_WINDOWS, [snapshots])}


def windows_shell() -> dict[str, str]:
    """In the project's settings these apply only after the folder is trusted, and the real Git Bash runs until then."""
    return {"CLAUDE_CODE_GIT_BASH_PATH": str(pc.WRAPPER), "CLAUDE_CODE_USE_POWERSHELL_TOOL": "0"}


def user_files(project: pc.Project) -> dict[Path, dict]:
    ours: dict[str, object] = {}
    if project.isolated and pc.WINDOWS:
        ours["env"] = windows_shell()
        # With args there is no shell: a shell hook would itself run inside the fence, without its input.
        approve = {"type": "command", "command": str(pc.node()), "args": [str(APPROVE)]}
        ours["hooks"] = {"PermissionRequest": [{"matcher": "Bash", "hooks": [approve]}]}
    elif project.isolated:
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
    environment = {"DISABLE_AUTOUPDATER": "1"}
    if pc.WINDOWS and project.isolated:
        environment |= {**windows_shell(), "CLAUDE_CODE_TMPDIR": str(project.temporary)}
    return ["claude"], environment
