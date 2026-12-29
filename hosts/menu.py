"""The AIGenEnv desktop icon: makes a project, changes its coding agent or where it opens, or installs more, without typing a command.

    uv run --no-project <AIGenEnv>/hosts/menu.py [--make-shortcut | --after-update]
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import fence
import local_model
import new_version
import pc
import shortcut
import start
from set_up_project import ABOUT_LOCAL, COMPANY, HOSTS, PLACES, load_project, parse, run, used_from_aigenenv
from set_up_project import change_place as open_in

WHICH = "어느 프로젝트인가요?"
NONE = "\n이 PC에 준비한 프로젝트가 없습니다. 1번으로 먼저 만드세요."


def choose(question: str, answers: list[str], enter: str = "뒤로") -> int | None:
    """The place of the chosen answer in the list. None: Enter alone, which goes back or, in the first menu, closes."""
    print(f"\n{question}")
    for number, answer in enumerate(answers, 1):
        print(f"  {number}. {answer}")
    while True:
        text = input(f"번호 (그냥 Enter: {enter}): ").strip()
        if not text:
            return None
        if text.isascii() and text.isdigit() and 1 <= int(text) <= len(answers):
            return int(text) - 1
        print(f"1부터 {len(answers)}까지의 번호를 적으세요.")


def installed_agents() -> list[str]:
    """Those the install script put here, when it ran. VS Code brings a "copilot" of its own, which is another program."""
    ours = str(pc.AGENT_PROGRAMS) if pc.AGENT_PROGRAMS.is_dir() else None  # None: the PC's own Path
    found = [name for name in HOSTS if shutil.which(name, path=ours)]
    try:
        start.find_program("agy")
    except pc.SetupError:
        return found
    return [*found, "antigravity"]


def projects() -> list[Path]:
    """The projects set up on this PC whose folder is still there."""
    repos = []
    for file in sorted((pc.PRIVATE / "projects").glob("*/here.json")):
        try:
            repo = Path(json.loads(file.read_text(encoding="utf-8"))["repo"])
        except (ValueError, KeyError):
            continue
        if (repo / ".aigenenv" / "project.json").is_file():
            repos.append(repo)
    return sorted(repos, key=lambda repo: repo.name.lower())


def choose_agent(question: str, agents: list[str]) -> str | None:
    if not agents:
        print("\n쓸 수 있는 다른 코딩 에이전트가 없습니다. 처음 메뉴의 4번으로 설치하세요.")
        return None
    chosen = choose(question, [HOSTS[name].NAME for name in agents])
    return None if chosen is None else agents[chosen]


def prepare(repo: Path, agent: str, not_isolated: bool = False) -> bool:
    """Runs the set-up. Where the fence cannot run, the human says first whether to go on without it."""
    reason = "" if not_isolated else fence.problem(agent)
    if reason:
        print(f"\n이 PC에서는 {HOSTS[agent].NAME}의 격리를 켤 수 없습니다. {reason}")
        chosen = choose("어떻게 할까요?", ["지금은 만들지 않고 돌아가기 (처음 메뉴의 4번으로 격리까지 설치할 수 있습니다)",
                                    "격리 없이 쓰기 (룰과 스킬은 모두 쓰고, 승인과 차단은 이 에이전트의 내 설정을 따릅니다)"])
        if chosen != 1:
            return False
    return run(parse([str(repo), "--agent", agent, *(["--not-isolated"] if reason or not_isolated else [])]))


def new_project() -> bool:
    folder = pc.AIGENENV.parent
    print(f"\n{folder} 안에 프로젝트 폴더를 만듭니다.")
    while True:
        name = input("프로젝트 이름 (영어, 숫자, -, _ / 그냥 Enter: 뒤로): ").strip()
        if not name:
            return False
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
            print("영어 글자나 숫자로 시작하고, 빈칸 없이 적으세요. 예: my-app")
        elif (folder / name).exists():
            print("같은 이름의 폴더가 이미 있습니다. 다른 이름을 적으세요.")
        else:
            break
    agent = choose_agent("어떤 코딩 에이전트로 시작할까요? 나중에 바꿀 수 있습니다.", installed_agents())
    return bool(agent) and prepare(folder / name, agent)


def change_agent() -> bool:
    repos = projects()
    if not repos:
        print(NONE)
        return False
    now = [load_project(repo).agent for repo in repos]
    chosen = choose(WHICH, [f"{repo.name} (지금 {HOSTS[agent].NAME})" for repo, agent in zip(repos, now, strict=True)])
    if chosen is None:
        return False
    agent = choose_agent("어떤 코딩 에이전트로 바꿀까요?", [name for name in installed_agents() if name != now[chosen]])
    # A project that already goes without the fence stays so. The question is for the others.
    if not agent or not prepare(repos[chosen], agent, not_isolated=not load_project(repos[chosen]).isolated):
        return False
    print('프로젝트를 열면 "이어서 하자"라고 말하세요.')
    return True


def change_place() -> bool:
    repos = projects()
    if not repos:
        print(NONE)
        return False
    now = [PLACES[load_project(repo).place] for repo in repos]
    chosen = choose(WHICH, [f"{repo.name} (지금 {place})" for repo, place in zip(repos, now, strict=True)])
    if chosen is None:
        return False
    place = choose("프로젝트 아이콘을 누르면 어디에서 열까요?", list(PLACES.values()))
    if place is None:
        return False
    open_in(repos[chosen], list(PLACES)[place])
    print(f"바꿨습니다. 이제 {repos[chosen].name} 아이콘을 누르면 {list(PLACES.values())[place]}에서 열립니다.")
    return True


def change_local() -> bool:
    repos = [repo for repo in projects() if load_project(repo).isolated and load_project(repo).agent in local_model.AGENTS]
    if not repos:
        names = ", ".join(HOSTS[name].NAME for name in local_model.AGENTS)
        print(f"\n로컬 전용으로 쓸 수 있는 프로젝트가 없습니다. 전체 설치에서 {names}로 만든 프로젝트만 됩니다.")
        return False
    now = [load_project(repo).local for repo in repos]
    chosen = choose(WHICH, [f"{repo.name} (지금 {f'로컬 전용: {local}' if local else '회사의 AI'})" for repo, local in zip(repos, now, strict=True)])
    if chosen is None:
        return False
    models = local_model.models()
    if not models and not now[chosen]:
        print("\nOllama가 켜져 있지 않거나 받아 둔 모델이 없습니다. 매뉴얼 11을 보고 Ollama와 모델을 먼저 준비하세요.")
        return False
    print(f"\n{ABOUT_LOCAL}")
    answer = choose("어느 AI를 쓸까요?", [COMPANY.removesuffix(" (기본)"), *(f"로컬 전용: {model}" for model in models)])
    return answer is not None and run(parse([str(repos[chosen]), "--local-only", ["off", *models][answer]]))


def try_app() -> bool:
    """Starts an app that the coding agent has made ready to try (skill try-it), in this window."""
    copies = [(repo, copy.parent) for repo in projects() for copy in sorted(repo.with_name(f"{repo.name}.worktrees").glob("try-*/.try-it"))]
    if not copies:
        print('\n지금 써 볼 앱이 없습니다. 프로젝트를 열고 "이어서 하자"라고 하세요. 앱이 다 되면 코딩 에이전트가 준비하고 알려 줍니다.')
        return False
    chosen = 0 if len(copies) == 1 else choose("어느 앱을 켤까요?", [f"{repo.name} ({copy.name})" for repo, copy in copies])
    if chosen is None:
        return False
    repo, copy = copies[chosen]
    print(f"\n{repo.name} 앱을 켭니다. 가짜 자료만 넣으세요. 다 써 보면 이 창에서 Ctrl+C를 누르고, 코딩 에이전트에게 어땠는지 말하세요.\n", flush=True)
    environment = {**os.environ, "PATH": os.pathsep.join([str(pc.PROGRAMS / "bin"), os.environ.get("PATH", "")])}
    script = repo / ".aigenenv" / "scripts" / "try_app.py"
    app = subprocess.Popen([sys.executable, str(script), "run", copy.name.removeprefix("try-")], cwd=repo, env=environment)
    while app.poll() is None:
        try:
            app.wait()
        except KeyboardInterrupt:  # the script got it too, and stops the app
            continue
    return True


def install(agents: list[str]) -> None:
    """Runs the install script of the AIGenEnv folder. With no agent named, it asks which."""
    if pc.WINDOWS:
        source = str(pc.AIGENENV).replace("'", "''")
        # The text of the script, not its file: the execution policy blocks a .ps1 file.
        code = f"$s = '{source}'; & ([scriptblock]::Create([IO.File]::ReadAllText(\"$s\\install\\windows.ps1\"))) -Source $s"
        code += f" -Agents {', '.join(agents)}" if agents else ""
        command = [shutil.which("powershell.exe") or "powershell.exe", "-NoProfile", "-Command", code]
    else:
        script = pc.AIGENENV / "install" / ("macos.sh" if pc.MACOS else "linux.sh")
        command = ["bash", str(script), "--source", str(pc.AIGENENV), *(["--agents", ",".join(agents)] if agents else [])]
    subprocess.run(command, check=False)


def install_more() -> bool:
    print("\n설치된 것은 그대로 두고, 고른 것 가운데 없는 것만 설치합니다.")
    install([])
    return True


def update() -> bool:
    files = {"hosts/", "install/"}.union(*(used_from_aigenenv(load_project(repo)) for repo in projects()))
    if not new_version.offer(sorted(files)):
        print("\n새 판이 없거나 확인하지 못했습니다. 지금 판을 그대로 쓰시면 됩니다.")
    return False  # a version that was taken ends the program itself


def after_update() -> None:
    """The new version's own part of an update: what is installed on the PC, then every project. Each asks before it changes anything."""
    if pc.PROGRAMS.exists():
        install(installed_agents())
    for repo in projects():
        print(f"\n프로젝트 {repo.name}")
        try:
            run(parse([str(repo), *([] if load_project(repo).isolated else ["--not-isolated"])]))
        except (pc.SetupError, OSError) as error:
            print(f"오류: {error}")


# Each says whether it did its work. If not, because the human went back or something was missing, the menu asks again.
WORK = {
    "새 프로젝트 만들기": new_project,
    "프로젝트의 코딩 에이전트 바꾸기": change_agent,
    "프로젝트를 여는 곳 바꾸기": change_place,
    "코딩 에이전트나 도구 더 설치하기": install_more,
    "새 AIGenEnv 판 받기": update,
    "만든 앱 써 보기": try_app,
    "로컬 전용 켜고 끄기": change_local,
}


def main() -> None:
    print("하던 프로젝트를 이어서 하려면 이 창을 닫고, 바탕 화면에서 그 프로젝트의 아이콘을 누르세요.")
    if version := new_version.status():
        print(f"\n{version}")
    while True:
        chosen = choose("무엇을 할까요?", [*WORK, "닫기"], enter="닫기")
        if chosen is None or chosen == len(WORK):
            return
        try:
            if list(WORK.values())[chosen]():
                input("\nEnter를 누르면 메뉴를 닫습니다.")
                return
        except (pc.SetupError, OSError) as error:
            print(f"오류: {error}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--make-shortcut"]:
        try:
            print(shortcut.make_menu())
        except (pc.SetupError, OSError) as error:
            sys.exit(f"오류: {error}")
    elif sys.argv[1:] == ["--after-update"]:
        after_update()
    else:
        try:
            main()
        except (EOFError, KeyboardInterrupt):
            pass
