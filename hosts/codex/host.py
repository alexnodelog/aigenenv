"""Codex CLI: which files a project gets, what goes in the user's own settings, how it starts."""

import json
import tomllib
from pathlib import Path

import pc
from definitions import Definition

NAME = "Codex CLI"
SKILLS = ".agents/skills"
MODEL_PER_FILE = True
GUARDED = [".codex", ".agents/skills"]
RULES_LIMIT = 512 * 1024  # bytes of AGENTS.md; Codex's own limit of 32 KiB would cut the rules

# The managed requirements file (install script) allows only the profiles aigenenv and elsewhere, and Codex does not
# start where those names are undefined: before the folder is trusted, and in every other folder.
USER_PROFILE = Path(__file__).with_name("user-config.toml").read_text(encoding="utf-8")
USER_WINDOWS = '[windows]\nsandbox = "mxc"\n'


def user_folder() -> Path:
    return pc.HOME / ".codex"


def toml(value: object) -> str:
    """A JSON string is a TOML string."""
    return json.dumps(str(value), ensure_ascii=False)


def agent_file(definition: Definition, project: pc.Project) -> tuple[str, str]:
    lines = [f"name = {toml(definition.name)}", f"description = {toml(definition.description)}"]
    if definition.model:
        lines.append(f"model = {toml(definition.model)}")
    lines.append(f"developer_instructions = {toml(definition.body)}")
    return f".codex/agents/{definition.name}.toml", "\n".join(lines) + "\n"


def isolated_settings(project: pc.Project) -> str:
    environment = pc.tool_environment(project)
    if pc.WINDOWS:
        environment["GIT_CONFIG_GLOBAL"] = str(pc.FENCED_GIT_CONFIG)
    git = project.repo / ".git"
    folders = {
        **{path: "read" for path in [pc.PROGRAMS, *pc.SYSTEM_PROGRAMS]},
        project.worktrees: "write", git: "write", git / "hooks": "read", git / "config": "read",
        **{project.repo / path: "read" for path in GUARDED},
        user_folder(): "deny", pc.PRIVATE: "deny",
    }
    lines = [
        f"project_doc_max_bytes = {RULES_LIMIT}",
        'approvals_reviewer = "user"',
        # A command that fails inside the sandbox is never offered for a run outside it.
        "approval_policy = { granular = { sandbox_approval = false, rules = true, mcp_elicitations = true,"
        " request_permissions = false, skill_approval = true } }",
        'default_permissions = "aigenenv"',
        "", "[features]", "network_proxy = true",
        "", "[shell_environment_policy]", "ignore_default_excludes = false",
        "", "[shell_environment_policy.set]", *(f"{name} = {toml(value)}" for name, value in environment.items()),
        *(["", USER_WINDOWS.rstrip()] if pc.WINDOWS else []),
        "", "[permissions.aigenenv.filesystem]", '":minimal" = "read"',
        *(f"{toml(path)} = {toml(access)}" for path, access in folders.items()),
        # Only "." here: a rule in this table also applies in the folder of the copies, where the path is missing.
        "", '[permissions.aigenenv.filesystem.":workspace_roots"]', '"." = "write"',
        "", "[permissions.aigenenv.network]", "enabled = true",
        "", "[permissions.aigenenv.network.domains]", *(f'{toml(site)} = "allow"' for site in project.sites),
    ]
    return "\n".join(lines) + "\n"


def files(project: pc.Project) -> dict[str, object]:
    if project.isolated:
        return {".codex/config.toml": isolated_settings(project)}
    # Codex can no longer ask before every command in a folder whose rules it reads. This is the nearest: a command may
    # look, and it asks before one that writes or connects.
    lines = [
        f"project_doc_max_bytes = {RULES_LIMIT}", 'approvals_reviewer = "user"',
        'approval_policy = "on-request"', 'sandbox_mode = "read-only"',
    ]
    return {".codex/config.toml": "\n".join(lines) + "\n"}


def private_files(project: pc.Project) -> dict[Path, object]:
    return {}


def user_files(project: pc.Project) -> dict[Path, dict]:
    return {}  # TOML, added by user_text


def knows(own: str, repo: Path) -> bool:
    """Whether the human already answered Codex's question if this folder is trusted. Windows paths differ in case."""
    try:
        projects = tomllib.loads(own).get("projects", {})
    except tomllib.TOMLDecodeError as error:
        raise pc.SetupError(f"Codex 설정 파일을 읽을 수 없습니다. 먼저 고치세요: {user_folder() / 'config.toml'} ({error})") from None
    names = {name.casefold() if pc.WINDOWS else name for name in projects}
    return (str(repo).casefold() if pc.WINDOWS else str(repo)) in names


def user_text(project: pc.Project, own: str) -> tuple[Path, str]:
    """Adds what is missing to the user's config.toml, which Codex itself also writes to.

    The project is entered as trusted: in a folder that is not, Codex ignores the project's settings, its fence too.
    """
    parts = [own.rstrip()]
    if project.isolated:
        default, profiles = USER_PROFILE.split("\n\n", 1)
        if "default_permissions" not in own:
            parts.insert(0, default)  # in TOML what belongs to no table comes first
        if "[permissions.elsewhere]" not in own:
            parts.append(profiles.rstrip())
        if pc.WINDOWS and "[windows]" not in own:
            parts.append(USER_WINDOWS.rstrip())
        if not knows(own, project.repo):
            parts.append(f'[projects.{toml(project.repo)}]\ntrust_level = "trusted"')
    return user_folder() / "config.toml", "\n\n".join(part for part in parts if part) + "\n"


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    # Without --no-daemon a server left running is used again, possibly with older settings.
    return ["codex", "--no-daemon", "--add-dir", str(project.worktrees)], {}
