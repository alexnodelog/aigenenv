"""Writes down what helps to solve a problem with AIGenEnv, for the human to read and put in a GitHub issue.

    uv run --no-project <AIGenEnv>/hosts/report.py

It sends nothing. Names, folders, addresses and anything that looks like a key are taken out, and no command, no
conversation and no code goes in. An issue is public, so the human reads the file first.
"""

import getpass
import json
import platform
import re
import socket
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import fence
import pc
import start
from set_up_project import HOSTS, load_project, read_json

DAYS = 14
ISSUES = "https://github.com/alexnodelog/aigenenv/issues/new"
PACKAGES = json.loads((pc.AIGENENV / "install" / "versions.json").read_text(encoding="utf-8"))
MODULES = pc.PROGRAMS / "agents" / ("node_modules" if pc.WINDOWS else "lib/node_modules")
SCOPES = {"projects": "AIGenEnv 프로젝트에서만", "everywhere": "AIGenEnv 프로젝트와 다른 폴더 모두"}


def git_value(name: str) -> str:
    try:
        return subprocess.run(["git", "config", "--global", name], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False).stdout.strip()
    except OSError:
        return ""


def projects() -> list[Path]:
    records = sorted((pc.PRIVATE / "projects").glob("*/here.json"))
    return [Path(read_json(record)["repo"]) for record in records if "repo" in read_json(record)]


class Mask:
    """Takes out who this person is and where their work lies."""

    def __init__(self, repos: list[Path]) -> None:
        names = {str(pc.HOME): "<내 폴더>", pc.HOME.as_posix(): "<내 폴더>"}
        for number, repo in enumerate(repos, 1):
            names |= {str(repo): f"<프로젝트 {number}>", repo.as_posix(): f"<프로젝트 {number}>", repo.name: f"<프로젝트 {number}>"}
        people = [getpass.getuser(), pc.HOME.name, socket.gethostname(), git_value("user.name"), git_value("user.email")]
        names |= {name: "<이름>" for name in people if len(name) > 1 and name not in names}
        self.names = sorted(names.items(), key=lambda pair: -len(pair[0]))

    def __call__(self, text: str) -> str:
        for name, instead in self.names:
            text = re.sub(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", lambda _, word=instead: word, text, flags=re.IGNORECASE)
        text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<메일>", text)
        text = re.sub(r"(?i)\b(https?://)[^\s/@]+@", r"\1<이름>@", text)
        text = re.sub(r"(?i)\b([\w-]*(?:token|secret|password|api[_-]?key)[\w-]*\s*[=:]\s*)\S+", r"\1<가림>", text)
        text = re.sub(r"\b(?=[\w-]*[A-Za-z])(?=[\w-]*\d)[\w-]{24,}\b", "<가림>", text)
        # The programs' own folders say what went wrong. Any other may name something private, so its path goes, up to
        # a quote, a comma or the end of the line: a folder's name may hold spaces.
        text = re.sub(r"(?i)\b[A-Z]:[\\/](?!Program Files|ProgramData|Windows)[^\"',|\n]*", "<폴더>", text)
        return re.sub(r"(?<![\w.:/>])/(?!opt/aigenenv|etc/|usr/|Library/|dev/|n\b)[\w.-]+/[^\"',|\n]*", "<폴더>", text)


def versions() -> list[str]:
    system = f"{platform.system()} {platform.release()} {platform.version()} {platform.machine()}"
    lines = [f"- 운영체제: {system}", f"- 쓰는 곳: {SCOPES['projects' if pc.only_projects() else 'everywhere']}"]
    for name, package in {**PACKAGES["agents"], "srt": PACKAGES["srt"]}.items():
        installed = read_json(MODULES / package.get("package", "none") / "package.json").get("version")
        if installed:
            reason = fence.problem(name) if name in HOSTS else ""
            lines.append(f"- {name} {installed} (시험한 버전 {package['version']}){f': 격리를 켤 수 없음. {reason}' if reason else ''}")
    return lines


def project_lines(repos: list[Path]) -> list[str]:
    lines = []
    for number, repo in enumerate(repos, 1):
        try:
            project = load_project(repo)
            state = f"{project.agent}, {project.archetype or '아키타입 없음'}, {'격리' if project.isolated else '비격리'}"
            start.check(project)
            lines.append(f"- 프로젝트 {number}: {state}, 시작 점검 통과")
        except pc.SetupError as error:
            lines.append(f"- 프로젝트 {number}: {error}".replace("\n", " "))
    return lines or ["- 없음"]


def history() -> list[str]:
    """What the install and set-up logs say, without the names of the files they wrote."""
    oldest = f"install-{datetime.now().astimezone() - timedelta(days=DAYS):%Y-%m-%d}.log"
    lines = []
    for file in sorted(pc.PRIVATE.glob("install-*.log")):
        if file.name < oldest:
            continue
        for line in file.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith(("- ", "! ")) or re.match(r"\d{4}-\d\d-\d\dT", line):
                lines.append(line)
    return lines or ["없음"]


def main() -> int:
    repos = projects()
    text = "\n".join([
        "## 무엇을 하다가 어떤 문제가 생겼나요?", "(여기에 직접 써 주세요)", "",
        "## 이 PC", *versions(), "", "## 프로젝트", *project_lines(repos), "",
        f"## 최근 {DAYS}일의 설치와 준비 기록", "```", *history(), "```", "",
    ])
    file = pc.PRIVATE / f"report-{datetime.now().astimezone():%Y-%m-%d}.md"
    file.parent.mkdir(exist_ok=True)
    file.write_text(Mask(repos)(text), encoding="utf-8")
    print(f"보고서를 만들었습니다. 아무 데도 보내지 않았습니다: {file}")
    print("GitHub 이슈는 누구나 볼 수 있습니다. 파일을 열어 이름, 기관, 폴더 이름처럼 보이면 안 되는 것이 없는지 읽어 보세요.")
    print(f"그다음 내용을 복사해 여기에 붙여 넣으세요(GitHub 계정 필요): {ISSUES}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
