"""Tells the human that AIGenEnv has a newer version, and what of it concerns this project. They decide; nothing is taken unasked."""

import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pc

NOTES = "CHANGES.md"  # one heading per version, and under it a table: file | what changed | risk of not taking it | work it brings
VERSION = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


REMINDED = pc.PRIVATE / "new-version.json"  # when a project last looked for a new version, and which one the human was told of


def git(*arguments: str, seconds: int = 20) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(pc.AIGENENV), *arguments], capture_output=True, text=True, encoding="utf-8",
                              timeout=seconds, check=False, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def number(tag: str) -> tuple[int, ...]:
    return tuple(map(int, VERSION.match(tag).groups()))


def versions(seconds: int) -> tuple[str, str] | None:
    """The version here and the newest one, each empty when there is none. None: GitHub not reached."""
    here = git("describe", "--tags", "--abbrev=0", "--match", "v*") or ""
    listed = git("ls-remote", "--tags", "--refs", "origin", "v*", seconds=seconds)
    if listed is None:
        return None
    tags = [tag for line in listed.splitlines() if VERSION.match(tag := line.rpartition("/")[2])]
    return here if VERSION.match(here) else "", max(tags, key=number, default="")


def newer_version(quiet: bool = False) -> tuple[str, str] | None:
    """The version here and the newest one, when they differ. None: up to date, no release yet, or GitHub not reached."""
    found = versions(seconds=5 if quiet else 20)
    if found is None:
        if not quiet:
            print("새 AIGenEnv 버전이 있는지 확인하지 못했습니다(인터넷 연결). 지금 있는 버전으로 계속합니다.")
        return None
    return found if all(found) and number(found[1]) > number(found[0]) else None


def changes_for(project_files: list[str], here: str, newest: str) -> list[list[str]]:
    """Rows of the notes that name a file this project uses, and the changed files the notes forgot. A folder ends in a slash."""
    def used(name: str) -> bool:
        return any(name == file or (file.endswith("/") and name.startswith(file)) for file in project_files)

    if git("fetch", "--quiet", "origin", "tag", newest) is None:
        return []
    rows, version = [], (0, 0, 0)
    for line in (git("show", f"{newest}:{NOTES}") or "").splitlines():
        heading = re.match(r"^## (v\d+\.\d+\.\d+)\b", line)
        if heading:
            version = number(heading[1])
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if version > number(here) and len(cells) == 4 and used(cells[0].strip("`")):
            rows.append([cells[0].strip("`"), *cells[1:]])
    changed = [name for name in (git("diff", "--name-only", "-z", here, newest) or "").split("\0") if used(name)]
    explained = [row[0] for row in rows]
    return rows + [[name, "설명 없음", "모름", "모름"] for name in changed if not any(name == file or (file.endswith("/") and name.startswith(file)) for file in explained)]


def news() -> str:
    """One sentence when there is a newer version. Empty otherwise, also without a network."""
    found = newer_version(quiet=True)
    return f"새 AIGenEnv 버전이 있습니다: {found[1]} (지금 {found[0]})" if found else ""


def status() -> str:
    """What the menu says of the version when it opens."""
    found = versions(seconds=5)
    if found is None:
        return "새 AIGenEnv 버전이 있는지 확인하지 못했습니다(인터넷 연결). 지금 있는 버전을 그대로 쓰시면 됩니다."
    here, newest = found
    if not here or not newest:
        return ""
    if number(newest) > number(here):
        return f'새 AIGenEnv 버전이 있습니다: {newest} (지금 {here}). 받으려면 "새 AIGenEnv 버전 받기"를 고르세요.'
    return f"AIGenEnv는 최신 버전입니다({here})."


def remind() -> None:
    """At the start of a project. Looks once a day and tells of each version once, since most people open only their project."""
    try:
        seen = json.loads(REMINDED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    today = date.today().isoformat()
    if seen.get("looked") == today:
        return
    text = news()
    if text and text != seen.get("told"):
        print(f'\n{text}\n지금 받지 않아도 됩니다. 받으려면 바탕 화면의 "AIGenEnv"를 열어 "새 AIGenEnv 버전 받기"를 고르세요.')
        input("Enter를 누르면 프로젝트를 엽니다.")
    REMINDED.parent.mkdir(exist_ok=True)
    REMINDED.write_text(json.dumps({"looked": today, "told": text or seen.get("told", "")}, ensure_ascii=False), encoding="utf-8")


def offer(project_files: list[str]) -> bool:
    """Whether there is a newer version; asks whether to take it. When the human takes it, this program ends: its own files are the old ones."""
    found = newer_version()
    if not found:
        return False
    here, newest = found
    print(f"\n새 AIGenEnv 버전이 있습니다: {newest} (지금 {here})")
    rows = changes_for(project_files, here, newest)
    if rows:
        print("프로젝트가 쓰는 파일 중 바뀐 것:")
        for name, what, risk, work in rows:
            print(f"- {name}: {what}\n    안 받으면 생기는 위험: {risk}\n    받으면 할 일: {work}")
    else:
        print("프로젝트가 쓰는 파일 중 바뀐 것은 없습니다.")
    while (answer := input("\n지금 받을까요? (1: 지금 받기 / 2: 나중에) ").strip()) not in ("1", "2"):
        pass
    if answer == "2":
        print("지금 있는 버전으로 계속합니다. 다음에 다시 알려 드립니다.\n")
        return True
    if git("checkout", "--quiet", newest) is None:
        raise pc.SetupError(f"새 버전으로 바꾸지 못했습니다. {pc.AIGENENV}의 파일을 직접 고쳤는지 확인하세요. 아무것도 바뀌지 않았습니다.")
    print(f"\n{newest}을 받았습니다. 이어서 이 PC와 프로젝트를 새 버전에 맞춥니다.", flush=True)
    subprocess.run([sys.executable, str(Path(__file__).with_name("menu.py")), "--after-update"], check=False)
    input("\n끝났습니다. 하던 일은 다시 시작하세요. Enter를 누르면 닫힙니다.")
    sys.exit()
