"""Starts a project's coding agent, inside its fence if the project has one. The desktop shortcut runs this.

    uv run --no-project <AIGenEnv>/hosts/start.py <project folder> [options for the coding agent]
"""

import contextlib
import io
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import changed
import fence
import local_model
import new_version
import pc
from set_up_project import HOSTS, as_text, load_project, parse, run

HOME_OPEN = 3  # the test command's exit code when it can look into the user's folder


def find_program(name: str) -> str:
    """Only .cmd and .exe on Windows: npm's .ps1 starters are blocked by the execution policy."""
    own = Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" if pc.WINDOWS else pc.HOME / ".local" / "bin"
    folders = [str(pc.AGENT_PROGRAMS), str(own), os.environ.get("PATH", "")]
    found = shutil.which(name, path=os.pathsep.join(folders))
    if not found:
        raise pc.SetupError(f"{name}이(가) 설치되어 있지 않습니다. 설치 스크립트를 실행해 이 에이전트를 고르거나, 격리 없이 쓰려면 이 에이전트를 직접 설치하세요.")
    return found


def check(project: pc.Project) -> None:
    host = HOSTS[project.agent]
    missing = [path for path in host.files(project) if not (project.repo / path).is_file()]
    missing += [str(path) for path in host.private_files(project) if not path.is_file()]
    if missing:
        raise pc.SetupError(f"이 PC에서 프로젝트 준비를 다시 해야 합니다. 없는 파일: {', '.join(missing)}")
    if not project.isolated:
        return
    reason = fence.problem(project.agent)
    if reason:
        raise pc.SetupError(f"격리를 켤 수 없어 시작하지 않았습니다. {reason}")
    changed = changed_settings(project)
    if changed:
        raise pc.SetupError(
            f"보호 설정이 AIGenEnv가 만든 내용과 달라 시작하지 않았습니다: {', '.join(changed)}\n"
            "누가 고쳤거나, AIGenEnv를 업데이트한 뒤 프로젝트 준비를 아직 하지 않은 것입니다. 이 명령으로 다시 준비하면 원래대로 돌아갑니다.\n"
            f'uv run --no-project "{Path(__file__).with_name("set_up_project.py").as_posix()}" "{project.repo.as_posix()}"'
        )
    if pc.WINDOWS and project.agent in ("claude", "opencode"):
        try_wrapper(project)


def changed_settings(project: pc.Project) -> list[str]:
    """A program that runs outside a fence, in another folder, can write here too. A weaker file must not start."""
    host = HOSTS[project.agent]
    wanted = {project.repo / name: value for name, value in host.files(project).items()} | host.private_files(project)
    return [str(path) for path, value in wanted.items() if path.read_text(encoding="utf-8", errors="replace") != as_text(value)]


def say(text: str) -> None:
    """Shown while the window would otherwise stay empty. Left out when a program reads the output."""
    if sys.stdout.isatty():
        print(text, flush=True)


def try_wrapper(project: pc.Project) -> None:
    look = f"ls {shlex.quote(pc.HOME.as_posix())} >/dev/null 2>&1 && exit {HOME_OPEN}; exit 0"
    try:
        result = subprocess.run([str(pc.WRAPPER), "-c", look], cwd=project.repo, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=90, check=False)
    except subprocess.TimeoutExpired:
        raise pc.SetupError("격리 시험이 90초 안에 끝나지 않았습니다. 창을 닫고 바로가기를 다시 눌러 보세요.") from None
    if result.returncode == 0:
        return
    if result.returncode == HOME_OPEN:
        raise pc.SetupError(f"격리된 명령이 내 사용자 폴더({pc.HOME})를 볼 수 있어 시작하지 않았습니다. 설치 스크립트를 다시 실행하세요.")
    if "$Extend" in result.stderr:
        raise pc.SetupError("VS Code가 이 폴더의 파일을 쥐고 있어 격리를 켜지 못했습니다. VS Code를 닫고 다시 시작하세요.")
    raise pc.SetupError(f"격리 시험이 실패했습니다.\n{result.stderr.strip()}")


def full_environment(project: pc.Project, own: dict[str, str]) -> dict[str, str]:
    environment = {**os.environ, **pc.start_environment(project), **own}
    folders = [pc.PROGRAMS / "bin", pc.AGENT_PROGRAMS, *([pc.PROGRAMS / "pwsh"] if pc.WINDOWS else [])]
    environment["PATH"] = os.pathsep.join([*map(str, folders), os.environ.get("PATH", "")])
    return environment


def ready_model(project: pc.Project) -> tuple[pc.Project | None, int]:
    """Has the model on this PC loaded, and says how many tokens it reads at once. None: the human left it at that.

    Without the model a project that may also use a company's asks whether to go on with that. One that may not stops.
    """
    if not project.local:
        return project, 0
    try:
        local_model.check(project.local)
        say(f"내 PC의 오픈 모델 {project.local}을(를) 켜고 있습니다. 몇 분 걸릴 수 있습니다.")
        return project, local_model.load(project.local)
    except pc.SetupError as error:
        if project.only or not sys.stdin.isatty():
            raise
        print(f"\n{error}")
    if input("\n이번부터 상용 AI로 열까요? (y: 예 / 그냥 Enter: 닫기) ").strip().lower() != "y":
        return None, 0
    with contextlib.redirect_stdout(io.StringIO()):  # the set-up's own report
        run(parse([str(project.repo), "--use", "company", "--yes", "--no-shortcut", *([] if project.isolated else ["--not-isolated"])]))
    return load_project(project.repo), 0


def main(arguments: list[str]) -> int:
    if not arguments:
        print(__doc__)
        return 2
    try:
        project = load_project(Path(arguments[0]).resolve())
        project, length = ready_model(project)
        if project is None:
            return 1
        if project.isolated:
            say("격리가 켜지는지 확인하고 있습니다. 20초 넘게 걸릴 수 있으니 창을 닫지 말고 기다려 주세요.")
        check(project)
        command, own = HOSTS[project.agent].start(project)
        program = find_program(command[0])
        if project.local:
            own |= local_model.environment()
        environment = full_environment(project, own)
        if project.only and project.agent == "opencode":
            HOSTS["opencode"].check_local(project, program, environment)
    except pc.SetupError as error:
        print(f"오류: {error}", file=sys.stderr)
        if sys.stdin.isatty():
            input("Enter를 누르면 닫힙니다.")
        return 1
    if sys.stdin.isatty():
        if not project.only:  # it looks on GitHub
            new_version.remind()
        if project.local and 0 < length < local_model.FEWEST:
            print(f"\n주의: Ollama가 한 번에 {length:,}토큰만 읽습니다. 룰과 내 지시의 앞부분이 잘려 AI가 엉뚱한 답을 합니다."
                  f"\nOllama 설정에서 Context length를 64k로 늘린 뒤 다시 여세요(매뉴얼 11의 3절).")
            input("이대로 열려면 Enter를 누르세요.")
        changed.ask(project)
    if project.agent == "codex" and (notice := HOSTS["codex"].notice(project)):
        say(notice)
    if project.model:  # who never chose a model on this PC need not hear of it
        model = f" ({project.local})" if project.local else ""
        say(f"지금 모델: {local_model.ABOUT[project.use]}{model}. 바꾸려면 창을 닫고 바탕 화면의 AIGenEnv에서 \"{local_model.MENU}\"를 누르세요.")
    say(f"{HOSTS[project.agent].NAME}을(를) 불러오고 있습니다.")
    ended = subprocess.run([program, *command[1:], *arguments[1:]], cwd=project.repo, env=environment, check=False).returncode
    if sys.stdin.isatty():
        changed.ask(project)
    return ended


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
