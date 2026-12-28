"""Starts a project's coding agent inside its fence. The desktop shortcut runs this.

    uv run --no-project <AIGenEnv>/hosts/start.py <project folder> [options for the coding agent]
"""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import fence
import new_version
import pc
from set_up_project import HOSTS, as_text, load_project

NOT_ISOLATED = """격리 없이 여는 프로젝트입니다(비격리 모드).
- 에이전트가 실행하는 명령마다 승인 창이 뜹니다. 무엇을 하는 명령인지 읽고 승인하세요.
- 저장소 밖 파일을 지우거나 고치는 명령은 거절하세요. git으로 되돌릴 수 없습니다.
- 서브에이전트도 명령마다 멈추므로 느립니다.
- 파일 백업(예: OneDrive·파일 히스토리)을 켜 두세요."""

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
    if project.isolated:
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
    if project.isolated and pc.WINDOWS and project.agent in ("claude", "opencode"):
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


def main(arguments: list[str]) -> int:
    if not arguments:
        print(__doc__)
        return 2
    try:
        project = load_project(Path(arguments[0]).resolve())
        if project.isolated:
            say("격리가 켜지는지 확인하고 있습니다. 20초 넘게 걸릴 수 있으니 창을 닫지 말고 기다려 주세요.")
        check(project)
        command, own = HOSTS[project.agent].start(project)
        program = find_program(command[0])
    except pc.SetupError as error:
        print(f"오류: {error}", file=sys.stderr)
        if sys.stdin.isatty():
            input("Enter를 누르면 닫힙니다.")
        return 1
    if sys.stdin.isatty():
        new_version.remind()
    if not project.isolated:
        print(NOT_ISOLATED)
        if project.agent == "codex":
            print("- Codex는 파일을 읽기만 하는 명령은 묻지 않고 실행할 수 있습니다.")
    say(f"{HOSTS[project.agent].NAME}을(를) 불러오고 있습니다.")
    environment = {**os.environ, **pc.start_environment(project), **own}
    folders = [pc.PROGRAMS / "bin", pc.AGENT_PROGRAMS, *([pc.PROGRAMS / "pwsh"] if pc.WINDOWS else [])]
    environment["PATH"] = os.pathsep.join([*map(str, folders), os.environ.get("PATH", "")])
    return subprocess.run([program, *command[1:], *arguments[1:]], cwd=project.repo, env=environment, check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
