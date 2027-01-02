"""What AIGenEnv put on this PC and where, and the facts about one project. Standard library only."""

import hashlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path

WINDOWS = sys.platform == "win32"
MACOS = sys.platform == "darwin"
HOME = Path.home()
AIGENENV = Path(__file__).resolve().parent.parent

# Written by the install script. Only an administrator can change it, so a fenced command cannot.
PROGRAMS = Path(
    os.environ.get("AIGENENV_PROGRAMS")
    or (Path(os.environ["ProgramFiles"]) / "AIGenEnv" if WINDOWS else "/opt/aigenenv")
)
AGENT_PROGRAMS = PROGRAMS / "agents" if WINDOWS else PROGRAMS / "agents" / "bin"
SRT = AGENT_PROGRAMS / ("srt.cmd" if WINDOWS else "srt")
WRAPPER = PROGRAMS / "shell" / "bash.exe"
CERTIFICATES = PROGRAMS / "certificates.pem"
FENCED_GIT_CONFIG = PROGRAMS / "gitconfig-fenced"
# The human's choice at install: the coding agents work only in AIGenEnv projects (projects), or in other folders too
# (everywhere). Or, later, no fence at all: the rules and skills only (light).
SCOPE = PROGRAMS / "scope.txt"
ONLY_PROJECTS = PROGRAMS / "only-projects.mjs"
# Git, Node.js and PowerShell are there, and a fenced command runs them.
SYSTEM_PROGRAMS = [Path(os.environ["ProgramFiles"])] if WINDOWS else []

# This person's records. Outside every fence's readable paths.
PRIVATE = HOME / ".aigenenv"
COMMAND_LOG = PRIVATE / "logs"
# What was added to this person's own settings only because the agents work only in projects. hosts/scope.py takes it out.
ADDED = PRIVATE / "only-projects.json"
# Everything that was ever added to their settings. hosts/give_back.py takes it out when AIGenEnv is removed.
GIVEN = PRIVATE / "added-settings.json"


def scope() -> str:
    return SCOPE.read_text(encoding="utf-8").strip() if SCOPE.is_file() else ""


def only_projects() -> bool:
    return scope() == "projects"


def light() -> bool:
    return scope() == "light"


def node() -> Path:
    """The Node.js the install script put on this PC, which a fenced command can run."""
    if WINDOWS:
        return SYSTEM_PROGRAMS[0] / "nodejs" / "node.exe"
    return PROGRAMS / "bin" / "node"


PYTHON_SITES = ("pypi.org", "files.pythonhosted.org")
NODE_SITES = ("registry.npmjs.org", "nodejs.org", "cdn.playwright.dev")
GITHUB_DOWNLOADS = ("github.com", "release-assets.githubusercontent.com")
ANDROID_SITES = ("services.gradle.org", "plugins.gradle.org", "repo.maven.apache.org", "dl.google.com", "maven.google.com")
SITES = {
    "pc-app-python": PYTHON_SITES,
    "pc-app-electron": NODE_SITES + GITHUB_DOWNLOADS,  # the Electron program is a GitHub release
    "web-static": NODE_SITES,
    "web-python": PYTHON_SITES,
    "web-ts": NODE_SITES,
    "web-api": PYTHON_SITES + NODE_SITES,
    "mobile": NODE_SITES + ANDROID_SITES,
    "agent-plugin": PYTHON_SITES + NODE_SITES,
}
DEFAULT_SITES = PYTHON_SITES + ("registry.npmjs.org",)


class SetupError(Exception):
    """Shown to the human as it is."""


def project_key(repo: Path) -> str:
    """Folder name for one project's private files. The Windows shell wrapper computes the same (bash.cs)."""
    text = str(repo).lower() if WINDOWS else str(repo)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Project:
    repo: Path
    agent: str
    archetype: str = ""
    modules: tuple[str, ...] = ()
    own_rule: str = ""
    isolated: bool = True
    place: str = "terminal"  # where the desktop icon opens it: terminal or vscode
    use: str = "company"  # which model answers: a company's, one on this PC, or only one on this PC (local_model.USES)
    model: str = ""  # the model of Ollama's on this PC that it uses, or used last

    @property
    def local(self) -> str:
        """The model on this PC that answers now. Empty: a company's does."""
        return self.model if self.use != "company" else ""

    @property
    def only(self) -> bool:
        """Nothing that is typed may reach a company's AI."""
        return bool(self.local) and self.use == "only"

    @property
    def opens_in(self) -> str:
        """VS Code's panels do not get what the start command says of the model on this PC."""
        return "terminal" if self.local else self.place

    @property
    def worktrees(self) -> Path:
        return self.repo.with_name(f"{self.repo.name}.worktrees")

    @property
    def temporary(self) -> Path:
        # Beside the task folders: a fenced command on Windows cannot open the user's own temporary folder.
        return self.worktrees / ".tmp"

    @property
    def private(self) -> Path:
        return PRIVATE / "projects" / project_key(self.repo)

    @property
    def fence_settings(self) -> Path:
        return self.private / "fence.json"

    @property
    def rules(self) -> list[str]:
        chosen = [self.archetype] if self.archetype else [self.own_rule] if self.own_rule else []
        return ["GLOBAL_RULES.md", *(f"rules/{name}.md" for name in [*chosen, *self.modules])]

    @property
    def sites(self) -> list[str]:
        return list(SITES.get(self.archetype, DEFAULT_SITES))


OWN_FOLDERS = (".aigenenv/scripts", ".aigenenv/institution")


def own_paths(project: Project) -> list[str]:
    """The rules, the scripts, the forms and the record: what every fence keeps read-only. The project's own rule stays open."""
    institution = [".aigenenv/institution", "SECURE_CODING.md"] if "module-institution" in project.modules else []
    return [*(rule for rule in project.rules if rule != f"rules/{project.own_rule}.md"), ".aigenenv/scripts", ".aigenenv/project.json", *institution]


def as_patterns(paths: list[str]) -> list[str]:
    return [f"{path}/**" if path in OWN_FOLDERS else path for path in paths]


def own_files(project: Project, skills: str, role: str) -> list[str]:
    """What AIGenEnv put in the project and no agent should change, as patterns. The human's own skills and roles are not here."""
    return [
        *(f"{skills}/{folder.name}/**" for folder in sorted((AIGENENV / "skills").iterdir()) if folder.is_dir()),
        *(role.format(file.stem) for file in sorted((AIGENENV / "agents").glob("*.md"))),
        *as_patterns(own_paths(project)),
    ]


KEEP_FILES = ".aigenenv/scripts/keep_files.py"


def keep_files(project: Project) -> tuple[str, list[str]]:
    """The program that a project without the fence runs before its agent's commands, and its arguments.

    Without the script, as in a project folder that was moved, it does nothing: a failure would stop every command.
    """
    run = "import os, runpy, sys; sys.argv = sys.argv[1:]; os.path.exists(sys.argv[0]) and runpy.run_path(sys.argv[0], run_name='__main__')"
    return "uv", ["run", "--no-project", "python", "-c", run, str(project.repo / KEEP_FILES), project.agent]


def tool_environment(project: Project) -> dict[str, str]:
    """Places the package managers use inside the fence, where the user's folder is closed."""
    cache = project.repo / ".aigenenv" / "cache"
    # Without the install script there is no Python of ours, and uv gets its own.
    python = {"UV_PYTHON_INSTALL_DIR": PROGRAMS / "python", "UV_PYTHON_DOWNLOADS": "never"}
    environment = {
        **(python if project.isolated or (PROGRAMS / "python").is_dir() else {}),
        "UV_CACHE_DIR": cache / "uv",
        "UV_SYSTEM_CERTS": "true",
        "PNPM_HOME": cache / "pnpm-home",
        "pnpm_config_store_dir": cache / "pnpm-store",
        "PLAYWRIGHT_BROWSERS_PATH": cache / "playwright",
    }
    if MACOS and project.isolated:
        # There a closed .gitconfig is an error to git, not a missing file.
        environment["GIT_CONFIG_GLOBAL"] = FENCED_GIT_CONFIG
    return {name: str(value) for name, value in environment.items()}


def start_environment(project: Project) -> dict[str, str]:
    environment = {
        **tool_environment(project),
        "AIGENENV_AGENT": project.agent,
        "AIGENENV_WORKTREES": project.worktrees.as_posix(),
        "NODE_OPTIONS": "--use-system-ca",
    }
    if project.isolated and (WINDOWS or MACOS):
        # The system's own check of certificates does not work inside srt's fence.
        environment |= {
            "GIT_SSL_CAINFO": str(CERTIFICATES),
            "SSL_CERT_FILE": str(CERTIFICATES),
            "NODE_EXTRA_CA_CERTS": str(CERTIFICATES),
        }
    if WINDOWS and project.isolated and project.agent == "claude":
        # Claude Code itself reads the system's certificates, and warns in red about two of Windows' own in this
        # file. Its commands still get the file: the shell wrapper sets the name inside the fence.
        del environment["NODE_EXTRA_CA_CERTS"]
    return environment


def srt_settings(project: Project, guarded: list[str], readable: list[Path]) -> dict:
    """The fence of OpenCode everywhere and of Claude Code on Windows.

    On Windows srt creates a guarded path that is missing: an empty file, or an empty folder when the
    path ends in a slash. So another agent's settings are guarded as folders only.
    """
    # On Windows the commands run as another account, which cannot open the user's folder anyway. Closing that
    # folder here would make srt change C:\Users, which only an administrator may.
    hidden = [PRIVATE] if WINDOWS else [HOME]
    if not WINDOWS:
        readable = [*readable, project.repo, project.worktrees]
    network: dict = {"allowedDomains": project.sites, "deniedDomains": []}
    if WINDOWS:
        # Must match how srt was installed on this PC, or srt runs nothing.
        network["allowLocalBinding"] = (PROGRAMS / "localhost-open").exists()
    return {
        "filesystem": {
            "denyRead": [str(path) for path in hidden],
            "allowRead": [str(path) for path in readable],
            "allowWrite": [str(path) for path in [project.repo, project.worktrees, *(readable if WINDOWS else [])]],
            "denyWrite": [f"{project.repo}{os.sep}{path}" for path in [*guarded, *own_paths(project), ".git/hooks", ".git/config"]],
        },
        "network": network,
    }
