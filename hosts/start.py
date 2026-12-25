"""Starts a project's coding agent inside its fence. The desktop shortcut runs this.

    uv run --no-project <AIGenEnv>/hosts/start.py <project folder> [options for the coding agent]
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import fence
import pc
from set_up_project import HOSTS, load_project

NOT_ISOLATED = """이 PC에서는 격리를 켤 수 없어 비격리 모드로 씁니다.
- 에이전트가 실행하는 명령마다 승인 창이 뜹니다. 무엇을 하는 명령인지 읽고 승인하세요.
- 저장소 밖 파일을 지우거나 고치는 명령은 거절하세요. git으로 되돌릴 수 없습니다.
- 서브에이전트도 명령마다 멈추므로 느립니다.
- 파일 백업(예: OneDrive·파일 히스토리)을 켜 두세요."""


def find_program(name: str) -> str:
    """Only .cmd and .exe on Windows: npm's .ps1 starters are blocked by the execution policy."""
    own = Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" if pc.WINDOWS else pc.HOME / ".local" / "bin"
    folders = [str(pc.AGENT_PROGRAMS), str(own), os.environ.get("PATH", "")]
    found = shutil.which(name, path=os.pathsep.join(folders))
    if not found:
        raise pc.SetupError(f"{name}이(가) 설치되어 있지 않습니다. 설치 스크립트를 다시 실행해 이 에이전트를 고르세요.")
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
    if project.agent == "antigravity":
        wanted = host.files(project)[".agents/fence.mjs"]
        if (project.repo / ".agents/fence.mjs").read_text(encoding="utf-8") != wanted:
            raise pc.SetupError(".agents/fence.mjs가 바뀌어 있습니다. 프로젝트 준비를 다시 하세요.")
    if project.isolated and pc.WINDOWS and project.agent in ("claude", "opencode"):
        try_wrapper(project)


def try_wrapper(project: pc.Project) -> None:
    result = subprocess.run([str(pc.WRAPPER), "-c", "exit 0"], cwd=project.repo, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=90, check=False)
    if result.returncode == 0:
        return
    if "$Extend" in result.stderr:
        raise pc.SetupError("VS Code가 이 폴더의 파일을 쥐고 있어 격리를 켜지 못했습니다. VS Code를 닫고 다시 시작하세요.")
    raise pc.SetupError(f"격리 시험이 실패했습니다.\n{result.stderr.strip()}")


def main(arguments: list[str]) -> int:
    if not arguments:
        print(__doc__)
        return 2
    try:
        project = load_project(Path(arguments[0]).resolve())
        check(project)
        command, own = HOSTS[project.agent].start(project)
        program = find_program(command[0])
    except pc.SetupError as error:
        print(f"오류: {error}", file=sys.stderr)
        if sys.stdin.isatty():
            input("Enter를 누르면 닫힙니다.")
        return 1
    if not project.isolated:
        print(NOT_ISOLATED)
    environment = {**os.environ, **pc.start_environment(project), **own}
    folders = [pc.PROGRAMS / "bin", pc.AGENT_PROGRAMS, *([pc.PROGRAMS / "pwsh"] if pc.WINDOWS else [])]
    environment["PATH"] = os.pathsep.join([*map(str, folders), os.environ.get("PATH", "")])
    return subprocess.run([program, *command[1:], *arguments[1:]], cwd=project.repo, env=environment, check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
