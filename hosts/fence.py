"""Whether this PC can run a coding agent's commands inside a fence."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pc

MANAGED = {
    "codex": Path(os.environ.get("ProgramData", "")) / "OpenAI/Codex/requirements.toml" if pc.WINDOWS else Path("/etc/codex/requirements.toml"),
    "copilot": Path(os.environ.get("ProgramFiles", "")) / "GitHubCopilot/managed-settings.json" if pc.WINDOWS
    else Path("/Library/Application Support/GitHubCopilot/managed-settings.json") if pc.MACOS else Path("/etc/github-copilot/managed-settings.json"),
}
# Lets nothing run in a project that was opened without the start command, and so without the fence. Where the agents
# work only in projects, another hook is at the same place.
COPILOT_HOOK = Path(os.environ.get("ProgramData", "")) / "GitHub/Copilot/policy.d/aigenenv.json" if pc.WINDOWS else Path("/etc/github-copilot/policy.d/aigenenv.json")
LINUX_PROGRAMS = {
    "claude": ["bwrap", "socat"],
    "opencode": ["bwrap", "socat", "rg"],
    "codex": ["bwrap"],
    "copilot": ["bwrap", "slirp4netns", "ip", "iptables", "unshare", "nsenter"],
    "antigravity": ["bwrap"],
}
# Windows' own sandbox, which Codex and Copilot use, came with a Windows update: the build, and the update's number
# in it. https://github.com/microsoft/mxc/blob/main/docs/backends/process-container/os-version-support.md
OLDEST_WINDOWS_BUILD = 26100  # 24H2
OLDEST_UPDATES = {26100: 9278, 26200: 9278, 26300: 9550, 28000: 2804}


def runs(command: list[str]) -> bool:
    try:
        return subprocess.run(command, capture_output=True, timeout=60, check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def problem(agent: str) -> str:
    """Why the fence cannot run here, for the human. Empty when it can, and where they want none."""
    if pc.light():
        return ""
    if agent in MANAGED and not MANAGED[agent].is_file():
        return f"관리 설정 파일이 없습니다: {MANAGED[agent]}"
    if agent == "copilot" and not COPILOT_HOOK.is_file():
        return f"관리 설정 파일이 없습니다. 설치 스크립트를 다시 실행하세요: {COPILOT_HOOK}"
    if agent == "opencode" and not pc.SRT.is_file():
        return f"보호 장치 srt가 없습니다: {pc.SRT}"
    if agent == "antigravity" and not pc.node().is_file():
        return f"울타리 점검에 필요한 Node.js가 없습니다: {pc.node()}"
    if pc.WINDOWS:
        return windows_problem(agent)
    if pc.MACOS:
        return "" if shutil.which("sandbox-exec") else "sandbox-exec가 없습니다."
    return linux_problem(agent)


def windows_problem(agent: str) -> str:
    if agent in ("claude", "opencode"):
        if not pc.WRAPPER.is_file():
            return f"셸 감싸기 프로그램이 없습니다: {pc.WRAPPER}"
        if not pc.SRT.is_file():
            return f"보호 장치 srt가 없습니다: {pc.SRT}"
        return "" if runs(["net.exe", "user", "srt-sandbox"]) else "srt가 쓰는 Windows 계정(srt-sandbox)이 없습니다."
    build, update = sys.getwindowsversion().build, windows_update()
    if build < OLDEST_WINDOWS_BUILD:
        return f"Windows 11 24H2 이상이 필요합니다(지금 빌드 {build})."
    if update < OLDEST_UPDATES.get(build, 0):
        return f"Windows 업데이트가 필요합니다. 지금 빌드는 {build}.{update}이고 {build}.{OLDEST_UPDATES[build]} 이상이어야 합니다."
    return ""


def windows_update() -> int:
    """The part after the dot in the build that winver shows."""
    import winreg

    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as key:
        return winreg.QueryValueEx(key, "UBR")[0]


def linux_problem(agent: str) -> str:
    folders = os.pathsep.join([os.environ.get("PATH", ""), "/usr/sbin", "/sbin"])
    missing = [name for name in LINUX_PROGRAMS[agent] if not shutil.which(name, path=folders)]
    if missing:
        return f"설치되지 않은 프로그램: {', '.join(missing)}"
    if not runs(["bwrap", "--unshare-all", "--ro-bind", "/", "/", "true"]):
        return "bubblewrap이 실행되지 않습니다(Ubuntu의 AppArmor 제한일 수 있음)."
    if agent == "copilot" and not os.access("/dev/net/tun", os.R_OK | os.W_OK):
        return "/dev/net/tun을 일반 사용자가 열 수 없습니다."
    return ""
