"""Tells the human which of AIGenEnv's own files in a project are no longer what the set-up wrote, and puts them back if they want.

The rules, skills and roles are what makes a project come out as AIGenEnv says. The human may change them; an agent that
does so along the way should not go unnoticed. Asked at the start and when the agent is closed, once for each change.
"""

import json
import subprocess
from pathlib import Path

import pc
from set_up_project import (
    RECORD,
    SETTINGS,
    as_text,
    digest,
    merge,
    on_disk,
    read_json,
    write_file,
)


def changed_files(repo: Path) -> dict[str, str]:
    """Repository path → what is there now, "" for a file that is gone."""
    now = {name: (on_disk(repo / name), made) for name, made in read_json(repo / RECORD).get("files", {}).items()}
    return {name: digest(text) if text is not None else "" for name, (text, made) in now.items() if text is None or digest(text) != made}


def right_settings(project: pc.Project) -> dict[Path, str]:
    """The agent's settings that no longer refuse a change of our files, each with the text that does.

    Only without the fence: with it start.py opens nothing on other settings. In a file that also holds the human's own
    settings only ours count, and the human's stay.
    """
    made = read_json(project.private / SETTINGS)
    right = {Path(name): text for name, text in made.get("whole", {}).items() if on_disk(Path(name)) != text}
    for name, ours in made.get("added", {}).items():
        now = read_json(Path(name))
        wanted = merge({key: value for key, value in now.items() if key != "disableAllHooks"}, ours)
        wanted |= {key: value for key, value in ours.items() if key.startswith("aigenenv")}  # nothing was added inside it, such as "off"
        if wanted != now:
            right[Path(name)] = as_text(wanted)
    return right


def git(repo: Path, *arguments: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    if done.returncode != 0:
        raise pc.SetupError(f"되돌리지 못했습니다. {done.stderr.strip()}")
    return done.stdout.strip()


def put_back(repo: Path, names: list[str]) -> None:
    """From the commit of the last set-up, which holds these files as the record describes them."""
    git(repo, "checkout", git(repo, "log", "-1", "--format=%H", "--", RECORD), "--", *names)
    if git(repo, "diff", "--name-only", "HEAD", "--", *names):
        git(repo, "commit", "--quiet", "-m", "chore: put AIGenEnv's own files back", "--", *names)


def ask(project: pc.Project) -> None:
    file = project.private / "changed.json"
    try:
        found, settings = changed_files(project.repo), right_settings(project)
    except pc.SetupError as error:
        print(error)
        return
    names = {path: path.relative_to(project.repo).as_posix() if path.is_relative_to(project.repo) else str(path) for path in settings}
    files = list(found)
    # The human's own settings beside ours may change every day, which is no new question.
    whole = read_json(project.private / SETTINGS).get("whole", {})
    found |= {names[path]: digest(on_disk(path) or "") if str(path) in whole and path.is_file() else "changed" if path.is_file() else "" for path in settings}
    if not found:
        file.unlink(missing_ok=True)
        return
    if found == read_json(file):
        return
    print("\nAIGenEnv가 넣은 파일이 처음과 다릅니다. 룰이나 스킬이 바뀌면 보안 점검이나 산출물이 빠질 수 있습니다.")
    if settings:
        print(f"{', '.join(names.values())}: 이 설정이 바뀌면 에이전트가 AIGenEnv의 파일을 고쳐도 거절하지 못할 수 있습니다. 되돌려도 직접 정한 다른 설정은 그대로입니다.")
    print("".join(f"- {name}{'' if there else ' (없어짐)'}\n" for name, there in found.items()), end="")
    print("  1. 그대로 두기 (기본): 일부러 고쳤을 때. 더 바뀌기 전에는 다시 묻지 않습니다.")
    print("  2. 원래대로 되돌리기")
    try:
        while (answer := input("번호 (그냥 Enter: 1): ").strip()) not in ("", "1", "2"):
            pass
    except EOFError:  # nobody is there to answer; Windows calls the empty input NUL a terminal too
        return
    if answer == "2":
        try:
            if files:
                put_back(project.repo, files)
            for path, text in settings.items():
                write_file(path, text)
            print("되돌렸습니다.")
        except pc.SetupError as error:
            print(f"{error}\n그대로 둡니다.")
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(found), encoding="utf-8")
