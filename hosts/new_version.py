"""Tells the human that AIGenEnv has a newer version, and what of it concerns this project. They decide; nothing is taken unasked."""

import re
import subprocess

import pc

NOTES = "CHANGES.md"  # one heading per version, and under it a table: file | what changed | risk of not taking it | work it brings
VERSION = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def git(*arguments: str) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(pc.AIGENENV), *arguments], capture_output=True, text=True, encoding="utf-8", timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def number(tag: str) -> tuple[int, ...]:
    return tuple(map(int, VERSION.match(tag).groups()))


def newer_version() -> tuple[str, str] | None:
    """The version here and the newest one, when they differ. None: up to date, no release yet, or GitHub not reached."""
    here = git("describe", "--tags", "--abbrev=0", "--match", "v*")
    listed = git("ls-remote", "--tags", "--refs", "origin", "v*")
    if listed is None:
        print("새 AIGenEnv 판이 있는지 확인하지 못했습니다(인터넷 연결). 지금 있는 판으로 계속합니다.")
        return None
    tags = [tag for line in listed.splitlines() if VERSION.match(tag := line.rpartition("/")[2])]
    if not here or not VERSION.match(here) or not tags:
        return None
    newest = max(tags, key=number)
    return (here, newest) if number(newest) > number(here) else None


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
    changed = [name for name in (git("diff", "--name-only", here, newest) or "").splitlines() if used(name)]
    explained = [row[0] for row in rows]
    return rows + [[name, "설명 없음", "모름", "모름"] for name in changed if not any(name == file or (file.endswith("/") and name.startswith(file)) for file in explained)]


def offer(project_files: list[str]) -> bool:
    """Whether to go on. When the human takes the new version the set-up stops: what it installs comes first."""
    found = newer_version()
    if not found:
        return True
    here, newest = found
    print(f"\n새 AIGenEnv 판이 있습니다: {newest} (지금 {here})")
    rows = changes_for(project_files, here, newest)
    if rows:
        print("이 프로젝트가 쓰는 파일 중 바뀐 것:")
        for name, what, risk, work in rows:
            print(f"- {name}: {what}\n    안 받으면 생기는 위험: {risk}\n    받으면 할 일: {work}")
    else:
        print("이 프로젝트가 쓰는 파일 중 바뀐 것은 없습니다.")
    while (answer := input("\n지금 받을까요? (1: 지금 받기 / 2: 나중에) ").strip()) not in ("1", "2"):
        pass
    if answer == "2":
        print("지금 있는 판으로 계속합니다. 다음에 다시 알려 드립니다.\n")
        return True
    if git("checkout", "--quiet", newest) is None:
        raise pc.SetupError(f"새 판으로 바꾸지 못했습니다. {pc.AIGENENV}의 파일을 직접 고쳤는지 확인하세요. 아무것도 바뀌지 않았습니다.")
    print(f"\n{newest}을 받았습니다. 프로젝트는 아직 바꾸지 않았습니다.")
    if pc.PROGRAMS.exists():
        print('1. 이 창을 닫고 바탕 화면의 "AIGenEnv"를 다시 열어 "코딩 에이전트나 도구 더 설치하기"를 고르세요. 바뀐 것만 설치합니다.\n'
              "2. 그다음 방금 하던 일을 다시 하세요.")
    else:
        print("이 창을 닫고 방금 하던 일을 다시 하세요.")
    return False
