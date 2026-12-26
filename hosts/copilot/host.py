"""Copilot CLI: which files a project gets, what goes in the user's own settings, how it starts."""

import shutil
from pathlib import Path

import pc
from definitions import Definition, frontmatter

NAME = "GitHub Copilot CLI"
SKILLS = ".agents/skills"
MODEL_PER_FILE = True
GUARDED = [".github/agents", ".agents/skills"]
TOOLS = {"Read": "read", "Grep": "search", "Glob": "search", "Edit": "edit", "Write": "edit", "Bash": "execute", "Skill": "skill"}


def user_folder() -> Path:
    return pc.HOME / ".copilot"


def project_folder() -> Path:
    """Copilot's own folder while it works in a project, one for all projects.

    Only there does allowBypass: false belong. With it Copilot never asks to repeat a stopped command outside the
    fence. The administrator's hook refuses that too, but Copilot then throws away what the command printed.
    """
    return pc.PRIVATE / "copilot"


def agent_file(definition: Definition, project: pc.Project) -> tuple[str, str]:
    fields: dict[str, object] = {
        "name": definition.name,
        "description": definition.description,
        "tools": sorted({TOOLS[tool] for tool in definition.tools}),
        "include-custom-instructions": True,
    }
    if definition.model:
        fields["model"] = definition.model
    return f".github/agents/{definition.name}.agent.md", frontmatter(fields, definition.body)


def files(project: pc.Project) -> dict[str, object]:
    return {}


def private_files(project: pc.Project) -> dict[Path, object]:
    return {}


def user_files(project: pc.Project) -> dict[Path, dict]:
    if not project.isolated:
        return {}
    # Copilot reads these only from the user's settings. A relative path is taken from the folder it starts in,
    # so one entry serves every project and gives none of them another project's folder.
    sandbox = {
        "enabled": True,
        "allowDevToolAccess": False,
        "userPolicy": {
            "filesystem": {
                "readwritePaths": [".git", "${AIGENENV_WORKTREES:-.}"],
                "readonlyPaths": [str(path) for path in [pc.PROGRAMS, *pc.SYSTEM_PROGRAMS]] + GUARDED,
                "deniedPaths": [str(user_folder()), str(pc.PRIVATE)],
            },
            "network": {"allowOutbound": True, "allowedHosts": project.sites},
        },
    }
    hook = {
        "type": "command", "matcher": "bash|powershell|view|create|edit|apply_patch|grep|rg|glob",
        "exec": str(pc.node()), "args": ["-e", approve_code()], "timeoutSec": 10,
    }
    hooks = {"version": 1, "hooks": {"preToolUse": [hook]}}
    return {
        user_folder() / "settings.json": {"sandbox": sandbox},
        user_folder() / "hooks" / "aigenenv.json": hooks,
        project_folder() / "settings.json": {"sandbox": {**sandbox, "allowBypass": False}},
        project_folder() / "hooks" / "aigenenv.json": hooks,
    }


def approve_code() -> str:
    """The hook's program as one argument.

    Copilot runs the hook inside the fence, which hides AIGenEnv's own folder. No double quotes or & | < > %:
    a Windows shell on the way could change them.
    """
    lines = Path(__file__).with_name("approve-fenced.js").read_text(encoding="utf-8").splitlines()
    code = " ".join(line.strip() for line in lines if line.strip() and not line.strip().startswith("//"))
    return code.replace("__SETTINGS__", (user_folder() / "settings.json").as_posix())


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    command = ["copilot", "--add-dir", str(project.worktrees)]
    if project.isolated:
        # The managed settings turn --allow-all-tools off; these replace it inside the fence.
        command += ["--allow-tool=shell", "--allow-tool=write"]
    command += [f"--deny-tool=write({path}/**)" for path in GUARDED]
    environment = {"COPILOT_AUTO_UPDATE": "false"}
    if project.isolated:
        own = project_folder()
        if not (own / "settings.json").is_file():
            raise pc.SetupError(f"이 PC에서 프로젝트 준비를 다시 해야 합니다. 없는 파일: {own / 'settings.json'}")
        for name in ("config.json", "mcp-config.json"):  # who is signed in, and the human's own MCP servers
            if (user_folder() / name).is_file() and not (own / name).exists():
                shutil.copy(user_folder() / name, own / name)
        environment["COPILOT_HOME"] = str(own)
    return command, environment
