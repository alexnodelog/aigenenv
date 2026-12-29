"""Opens a project in VS Code. The desktop icon runs this, through open_project.py, when the human chose VS Code.

    uv run --no-project <AIGenEnv>/hosts/window.py <project folder>

Copilot's and Antigravity's panels take no fence from a project, only from VS Code's settings and environment. With one
of these agents the project opens in a window with a settings folder of its own, which gives the panel the fence of the
start command. It also starts beside a usual window that is open already. The extensions are the same in both.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pc
import start
from set_up_project import HOSTS, as_text, load_project, merge, read_json


def copilot_settings(project: pc.Project) -> dict:
    """The fence of the start command in VS Code's words: its panel gives Copilot these instead of Copilot's own."""
    file = HOSTS["copilot"].project_folder() / "settings.json"
    policy = HOSTS["copilot"].user_files(project)[file]["sandbox"]["userPolicy"]
    paths = policy["filesystem"]
    # VS Code fills in no environment variable, and takes only whole paths.
    writable = [str(project.repo / ".git"), str(project.worktrees)]
    readonly = [str(project.repo / path) for path in paths["readonlyPaths"]]  # a whole path stays as it is
    return {
        "chat.agent.sandbox.enabled": "on",
        "chat.agent.sandbox.allowUnsandboxedCommands": False,
        "chat.agent.sandbox.fileSystem.allowDevToolAccess": False,
        "chat.agent.sandbox.fileSystem.userConfiguredPaths": {
            "readwritePaths": writable, "readonlyPaths": readonly, "deniedPaths": paths["deniedPaths"],
        },
        "chat.agent.sandbox.network.allowedDomains": policy["network"]["allowedHosts"],
        # VS Code's own way to run an agent obeys no hook of ours.
        "chat.editor.localAgent.enabled": False,
        # The other agents in that chat's list would run without this project's fence. They have panels of their own.
        "chat.agentHost.claudeAgent.enabled": False,
        "chat.agentHost.codexAgent.enabled": False,
    }


def antigravity_settings(project: pc.Project) -> dict:
    return {"antigravity.serverArgs": ["--settings", str(HOSTS["antigravity"].session_settings(project))]}


SETTINGS = {"copilot": copilot_settings, "antigravity": antigravity_settings}


def prepare(project: pc.Project) -> list[str]:
    """Writes the window's settings. What VS Code's command line needs to open it."""
    data = project.private / "vscode"
    file = data / "User" / "settings.json"
    own = read_json(file)  # the human may have changed the colours there
    ours = SETTINGS[project.agent](project)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(as_text(merge({name: value for name, value in own.items() if name not in ours}, ours)), encoding="utf-8")
    opened = project.repo
    if project.agent == "copilot":
        # The project's own settings turn VS Code's chat off, Copilot's panel with it. Only a workspace file comes before them.
        opened = data / f"{project.repo.name}.code-workspace"
        opened.write_text(as_text({"folders": [{"path": str(project.repo)}], "settings": {"chat.disableAIFeatures": False}}), encoding="utf-8")
    return ["--user-data-dir", str(data), str(opened)]


def find_code() -> str:
    """VS Code's command. Its installer puts it on the Path only on Windows and Linux."""
    programs = [Path(os.environ.get(name, "-")) for name in ("LOCALAPPDATA", "ProgramFiles")]
    usual = (
        [programs[0] / "Programs" / "Microsoft VS Code" / "bin" / "code.cmd", programs[1] / "Microsoft VS Code" / "bin" / "code.cmd"] if pc.WINDOWS
        else [Path("/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code")] if pc.MACOS else []
    )
    found = shutil.which("code") or next((str(path) for path in usual if path.is_file()), None)
    if not found:
        raise pc.SetupError("VS Code가 없습니다. code.visualstudio.com에서 받아 설치하세요(매뉴얼 03).")
    return found


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print(__doc__)
        return 2
    try:
        project = load_project(Path(arguments[0]).resolve())
        if project.local:
            raise pc.SetupError("로컬 전용 프로젝트는 VS Code의 채팅 칸에서 열지 않습니다. 바탕 화면의 프로젝트 아이콘으로 여세요.")
        own: dict[str, str] = {}
        options = [str(project.repo)]
        if project.agent in SETTINGS and project.isolated:
            start.check(project)
            own = pc.start_environment(project) | HOSTS[project.agent].start(project)[1]
            options = prepare(project)
        code = find_code()
    except pc.SetupError as error:
        print(f"오류: {error}", file=sys.stderr)
        if sys.stdin.isatty():
            input("Enter를 누르면 닫힙니다.")
        return 1
    return subprocess.run([code, *options], env={**os.environ, **own}, check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
