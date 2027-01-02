"""The account a coding agent is signed in with: its name where the agent's own files tell it, and signing in with another."""

import base64
import json
import os
import subprocess
from pathlib import Path

import pc
import start
from set_up_project import HOSTS

# Each in the agent's own words, one after the other. A new sign-in takes the old one's place, except where the agent keeps several.
COMMANDS = {
    "claude": [["auth", "login"]],
    "codex": [["login"]],
    "copilot": [["login"]],
    "opencode": [["auth", "login", "--standalone"]],
    "antigravity": [["logout"], ["login"]],  # its sign-in does nothing while somebody is signed in
}
NOW = "지금 로그인한 계정"


def read(file: Path) -> dict:
    """Copilot's file begins with lines of comment."""
    try:
        lines = [line for line in file.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("//")]
        found = json.loads("\n".join(lines))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def found_name(agent: str) -> object:
    """These files are the agents' own and may change, so whatever is not there is no error."""
    if agent == "claude":
        return read(Path(os.environ.get("CLAUDE_CONFIG_DIR") or pc.HOME) / ".claude.json")["oauthAccount"]["emailAddress"]
    if agent == "codex":
        token = read(Path(os.environ.get("CODEX_HOME") or pc.HOME / ".codex") / "auth.json")["tokens"]["id_token"]
        middle = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(middle + "=" * (-len(middle) % 4)))["email"]
    if agent == "copilot":
        host = HOSTS["copilot"]
        for folder in (host.project_folder(), host.user_folder()):
            own = read(folder / "config.json")
            if last := own.get("lastLoggedInUser") or own.get("last_logged_in_user"):
                return last["login"]
    return ""


def name(agent: str) -> str:
    try:
        found = found_name(agent)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        found = ""
    if isinstance(found, str) and found.isprintable() and found:
        return found
    return f"{NOW} (무료 모델은 계정이 필요 없음)" if agent == "opencode" else NOW


def sign_in(project: pc.Project) -> bool:
    """Runs the agent's own sign-in in this window, with the folders the project's start command uses."""
    agent = HOSTS[project.agent]
    print(f"\n{agent.NAME}에 다른 계정으로 로그인합니다. 이 PC의 다른 프로젝트에서도 {agent.NAME}의 계정이 함께 바뀝니다.")
    if project.agent == "opencode":
        print("목록에서 연결할 곳을 고르세요.")
    else:
        print("브라우저에 로그인 화면이 열립니다. 전에 쓰던 계정이 그대로 나오면 그 사이트에서 먼저 로그아웃하세요.")
    command, own = agent.start(project)
    program, environment = start.find_program(command[0]), start.full_environment(project, own)
    ended = 0
    for words in COMMANDS[project.agent]:
        try:
            ended = subprocess.run([program, *words], cwd=project.repo, env=environment, check=False).returncode
        except KeyboardInterrupt:  # the human gave it up; the project still opens
            ended = 1
    if ended:
        print(f"\n로그인을 마치지 못했습니다. {agent.NAME}이(가) 열리면 거기서 로그인하세요.")
    return not ended
