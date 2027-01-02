"""Copilot CLI: which files a project gets, what goes in the user's own settings, how it starts."""

import json
import shutil
from pathlib import Path

import local_model
import pc
from definitions import Definition, frontmatter

NAME = "GitHub Copilot CLI"
SKILLS = ".agents/skills"
MODEL_PER_FILE = True
GUARDED = [".github/agents", ".agents/skills"]
# These settings serve every project, so all the rules there are. A project's own rule has another name and stays open.
OWN = [*pc.OWN_FOLDERS, ".aigenenv/project.json", "GLOBAL_RULES.md", "SECURE_CODING.md", *sorted(f"rules/{file.name}" for file in (pc.AIGENENV / "rules").glob("*.md"))]
TOOLS = {"Read": "read", "Grep": "search", "Glob": "search", "Edit": "edit", "Write": "edit", "Bash": "execute", "Skill": "skill"}


def user_folder() -> Path:
    return pc.HOME / ".copilot"


def project_folder() -> Path:
    """Copilot's own folder while it works in a project, one for all projects.

    The fence is set only here, so in any other folder Copilot is as it was before AIGenEnv. A project opened without
    the start command does not get this folder; there the administrator's hook lets nothing run.
    On a PC where the agents work only in projects the fence is on for the whole PC, so the usual folder serves, and
    VS Code's panel, which reads only that one, has the fence too.
    """
    if pc.only_projects():
        return user_folder()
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
    if project.isolated:
        return {}
    program, arguments = pc.keep_files(project)
    before = {"type": "command", "matcher": "bash|powershell|create|edit|apply_patch", "exec": program, "args": arguments, "timeoutSec": 20}
    return {".github/hooks/aigenenv.json": {"version": 1, "hooks": {"preToolUse": [before]}}}


def private_files(project: pc.Project) -> dict[Path, object]:
    return {}


def user_files(project: pc.Project) -> dict[Path, dict]:
    if not project.isolated:
        return {}
    # Copilot reads these only from the user's settings. A relative path is taken from the folder it starts in,
    # so one entry serves every project and gives none of them another project's folder.
    # VS Code's panel does not get the start command's environment, so there each project's tasks folder is named. The
    # price: a project's commands can write to the tasks folders of this PC's other Copilot projects.
    worktrees = [str(project.worktrees)] if pc.only_projects() else []
    sandbox = {
        "enabled": True,
        "failIfUnavailable": True,
        "allowBypass": False,  # never ask to repeat a stopped command outside the fence
        "allowDevToolAccess": False,
        "userPolicy": {
            "filesystem": {
                "readwritePaths": [".git", "${AIGENENV_WORKTREES:-.}", *worktrees],
                "readonlyPaths": [str(path) for path in [pc.PROGRAMS, *pc.SYSTEM_PROGRAMS]] + GUARDED + OWN,
                "deniedPaths": [str(user_folder()), str(pc.PRIVATE)],
            },
            "network": {"allowOutbound": True, "allowedHosts": project.sites},
        },
    }
    hook = {
        "type": "command", "matcher": "bash|powershell|view|create|edit|apply_patch|grep|rg|glob",
        "exec": str(pc.node()), "args": ["-e", approve_code()], "timeoutSec": 10,
    }
    return {
        project_folder() / "settings.json": {"sandbox": sandbox},
        project_folder() / "hooks" / "aigenenv.json": {"version": 1, "hooks": {"preToolUse": [hook]}},
    }


def approve_code() -> str:
    """The hook's program as one argument.

    Copilot runs the hook inside the fence, which hides AIGenEnv's own folder. No double quotes or & | < > %:
    a Windows shell on the way could change them.
    """
    lines = Path(__file__).with_name("approve-fenced.js").read_text(encoding="utf-8").splitlines()
    if pc.only_projects():
        lines = [line for line in lines if "/sandbox enable" not in line]  # the managed settings let nobody turn it off
    code = " ".join(line.strip() for line in lines if line.strip() and not line.strip().startswith("//"))
    return code.replace("__SETTINGS__", (project_folder() / "settings.json").as_posix())


def fenced(project: pc.Project) -> bool:
    """Whether the user's own settings, which the human may change too, still hold the folders the fence closes."""
    file = project_folder() / "settings.json"
    ours = user_files(project)[file]["sandbox"]["userPolicy"]["filesystem"]
    try:
        own = json.loads(file.read_text(encoding="utf-8"))["sandbox"]["userPolicy"]["filesystem"]
        return all(set(ours[name]) <= set(own[name]) for name in ("deniedPaths", "readonlyPaths"))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def use_local(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    """Options and environment for the model on this PC. Written anew at every start, since Copilot may change the file.

    Not in COPILOT_PROVIDER_BASE_URL and its like: with these /model offers no other model.
    """
    if not project.local:
        return [], {}
    limits = {"maxPromptTokens": local_model.CONTEXT - local_model.OUTPUT, "maxOutputTokens": local_model.OUTPUT}
    names = dict.fromkeys([project.local, *local_model.models()])
    file = project.private / "copilot-models.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({
        "providers": [{"name": "ollama", "type": "openai", "baseUrl": f"{local_model.ADDRESS}/v1", "wireApi": "responses"}],
        "models": [{"id": name, "provider": "ollama", **limits} for name in names],
    }), encoding="utf-8")
    # Offline: no sign-in, no web tools, no usage data, no look for updates.
    return ["--model", f"ollama/{project.local}"], {"COPILOT_PROVIDERS_CONFIG": str(file), **({"COPILOT_OFFLINE": "true"} if project.only else {})}


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    options, local = use_local(project)
    command = ["copilot", "--add-dir", str(project.worktrees), *options]
    if not project.isolated:
        own = pc.own_files(project, SKILLS, ".github/agents/{}.agent.md")
        return [*command, *(f"--deny-tool=write({path})" for path in own)], local
    # The managed settings turn --allow-all-tools off; these replace it inside the fence.
    command += ["--allow-tool=shell", "--allow-tool=write"]
    command += [f"--deny-tool=write({path}/**)" for path in GUARDED]
    command += [f"--deny-tool=write({path})" for path in pc.as_patterns(pc.own_paths(project))]
    environment = {"COPILOT_AUTO_UPDATE": "false", **local}
    if pc.only_projects() and not fenced(project):
        raise pc.SetupError(f"격리 설정이 없거나 달라 시작하지 않았습니다. 설치 스크립트를 다시 실행하세요: {user_folder() / 'settings.json'}")
    if not pc.only_projects():
        own = project_folder()
        if not (own / "settings.json").is_file():
            raise pc.SetupError(f"이 PC에서 프로젝트 준비를 다시 해야 합니다. 없는 파일: {own / 'settings.json'}")
        for name in ("config.json", "mcp-config.json"):  # who is signed in, and the human's own MCP servers
            if (user_folder() / name).is_file() and not (own / name).exists():
                shutil.copy(user_folder() / name, own / name)
        environment["COPILOT_HOME"] = str(own)
    return command, environment
