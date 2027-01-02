"""Codex CLI: which files a project gets, what goes in the user's own settings, how it starts."""

import json
import re
import tomllib
from pathlib import Path

import local_model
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
MARK = "[permissions.elsewhere]"  # in the user's config.toml once ours was added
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
        **{project.repo / path: "read" for path in [*GUARDED, *pc.own_paths(project)]},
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


OWN_LIMITS = {"sandbox_mode", "sandbox_workspace_write", "default_permissions", "permissions"}


def light_settings(project: pc.Project) -> str:
    """Without the fence: Codex's usual limits, which already keep skills and roles read-only, and our rules and scripts too.

    Limits that the human chose stay as they are. A sandbox_mode chosen later wins by itself: with it Codex reads no profile.
    """
    lines = [f"project_doc_max_bytes = {RULES_LIMIT}"]
    file = user_folder() / "config.toml"
    if not OWN_LIMITS & parsed(file.read_text(encoding="utf-8") if file.is_file() else "").keys():
        ours = [path.removesuffix("/**") for path in pc.own_files(project, SKILLS, ".codex/agents/{}*.toml") if not path.startswith(tuple(GUARDED))]
        # Full paths: under ":workspace_roots" they would also be looked for in the folder of the copies.
        lines += ['default_permissions = "aigenenv-light"', "", "[permissions.aigenenv-light]", 'extends = ":workspace"',
                  "", "[permissions.aigenenv-light.filesystem]", *(f'{toml(project.repo / path)} = "read"' for path in ours)]
    # Refused before Codex would ask, with full access too. Codex asks the human once per project whether this hook may run;
    # until the yes the profile above asks. The path is relative: Codex on Windows starts no hook with quotes in it, and a
    # folder may have a space. Started elsewhere in the project the script is not found, which must not stop the command.
    lines += ["", "[[hooks.PreToolUse]]", 'matcher = "Bash|apply_patch"', "", "[[hooks.PreToolUse.hooks]]", 'type = "command"',
              f'command = "uv run --no-project {pc.KEEP_FILES} codex || exit 0"', "timeout = 20"]
    return "\n".join(lines) + "\n"


def files(project: pc.Project) -> dict[str, object]:
    return {".codex/config.toml": isolated_settings(project) if project.isolated else light_settings(project)}


def private_files(project: pc.Project) -> dict[Path, object]:
    return {}


def user_files(project: pc.Project) -> dict[Path, dict]:
    return {}  # TOML, added by user_text


def parsed(own: str) -> dict:
    try:
        return tomllib.loads(own)
    except tomllib.TOMLDecodeError as error:
        raise pc.SetupError(f"Codex 설정 파일을 읽을 수 없습니다. 먼저 고치세요: {user_folder() / 'config.toml'} ({error})") from None


def trust_of(own: str, repo: Path) -> str | None:
    """The human's answer to Codex's question if this folder is trusted, None before it. Windows paths differ in case."""
    projects = {name.casefold() if pc.WINDOWS else name: project for name, project in parsed(own).get("projects", {}).items()}
    answer = projects.get(str(repo).casefold() if pc.WINDOWS else str(repo))
    return None if answer is None else answer.get("trust_level", "")


def user_text(project: pc.Project, own: str) -> tuple[Path, str]:
    """Adds what is missing to the user's config.toml, which Codex itself also writes to.

    The project is entered as trusted: in a folder that is not, Codex ignores the project's settings, its fence too.
    """
    parts = [own.rstrip()]
    default, profiles = USER_PROFILE.split("\n\n", 1)
    if "default_permissions" not in own:
        parts.insert(0, default)  # in TOML what belongs to no table comes first
    if MARK not in own:
        parts.append(profiles.rstrip())
    if pc.WINDOWS and "[windows]" not in own:
        parts.append(USER_WINDOWS.rstrip())
    if trust_of(own, project.repo) is None:
        parts.append(f'[projects.{toml(project.repo)}]\ntrust_level = "trusted"')
    return user_folder() / "config.toml", "\n\n".join(part for part in parts if part) + "\n"


def without_ours(own: str, before: str) -> str:
    """The user's config.toml without what user_text added. `before` is the file as it was: a part that it had stays."""
    for part in [*USER_PROFILE.split("\n\n", 1), USER_WINDOWS]:
        if part.strip() not in before:
            own = own.replace(part.strip(), "")
    return re.sub(r"\n{3,}", "\n\n", own).strip() + "\n"


def notice(project: pc.Project) -> str:
    """What the human should know before the first start: Codex asks in English whether the project's hook may run."""
    file = user_folder() / "config.toml"
    known = parsed(file.read_text(encoding="utf-8") if file.is_file() else "").get("hooks", {}).get("state", {})
    if project.isolated or any(name.casefold().startswith(str(project.repo / ".codex").casefold()) for name in known):
        return ""
    return ("Codex가 처음에 \"Hooks need review\"라고 물으면 \"Trust all and continue\"를 고르세요. "
            "에이전트가 AIGenEnv의 스킬, 역할, 룰을 고치려 할 때 거절하는 프로그램입니다. 한 번만 묻습니다.")


def start(project: pc.Project) -> tuple[list[str], dict[str, str]]:
    # Without --no-daemon a server left running is used again, possibly with older settings.
    command = ["codex", "--no-daemon", "--add-dir", str(project.worktrees)]
    if not project.local:
        return command, {}
    # Codex takes no provider from a project's settings. Its web search runs at OpenAI, so no other model has it.
    # No quotes: a value that is not TOML counts as text.
    chosen = {"model_provider": "ollama", "model": project.local, "model_context_window": local_model.CONTEXT, "web_search": "disabled"}
    if project.only:
        # One download stays: a public file with OpenAI's announcements, which its window fetches and no setting stops.
        # It carries nothing of the project.
        chosen |= dict.fromkeys(("check_for_update_on_startup", "analytics.enabled", "feedback.enabled", "features.plugins", "features.apps"), "false")
    return [*command, *(part for name, value in chosen.items() for part in ("-c", f"{name}={value}"))], {"CODEX_OSS_BASE_URL": f"{local_model.ADDRESS}/v1"}
