"""After the install script changed where the coding agents may work, brings this person's settings and projects in line.

    uv run --no-project <AIGenEnv>/hosts/scope.py [--without-fence | --fence]

The install script runs it. The choice itself is a file that only an administrator can change (pc.SCOPE).
Where the human changed to the light install, every project and their own settings lose what made the fence.
A project made before the install script ran has no fence. --without-fence names those projects and --fence gives it to
them. For both the install script reads the start of a line: "? " is a project that can have the fence, and "! " is for
"먼저 볼 것" of its result.
"""

import json
import sys
from pathlib import Path

import fence
import give_back
import pc
import set_up_project
from set_up_project import take_out


def leave_only_projects() -> None:
    added = set_up_project.read_json(pc.ADDED)
    for name, ours in added.items():
        file = Path(name)
        if not file.is_file():
            continue
        backup = file.with_name(f"{file.name}.before-aigenenv")
        left = take_out(set_up_project.read_json(file), ours, set_up_project.read_json(backup))
        if left:
            set_up_project.write_file(file, set_up_project.as_text(left))
        else:
            file.unlink()
        print(f"되돌림: {file}")
    pc.ADDED.unlink(missing_ok=True)


def without_fence() -> list[pc.Project]:
    records = [json.loads(file.read_text(encoding="utf-8")) for file in sorted((pc.PRIVATE / "projects").glob("*/here.json"))]
    repos = [Path(here["repo"]) for here in records if not here["isolated"]]
    return [set_up_project.load_project(repo) for repo in repos if (repo / set_up_project.RECORD).is_file()]


def named(project: pc.Project) -> str:
    return f"{project.repo} ({set_up_project.HOSTS[project.agent].NAME})"


def no_fence(project: pc.Project, reason: object) -> str:
    return f"! 보호를 켜지 못한 프로젝트: {named(project)}. {' '.join(str(reason).split())}"


def name_projects() -> int:
    for project in without_fence():
        reason = fence.problem(project.agent)
        print(no_fence(project, reason) if reason else f"? {named(project)}")
    return 0


def give_fence() -> int:
    for project in without_fence():
        if fence.problem(project.agent):
            print(no_fence(project, fence.problem(project.agent)))
            continue
        try:
            set_up_project.run(set_up_project.parse([str(project.repo), "--yes", "--no-shortcut"]))
            print(f"보호를 켰습니다: {named(project)}")
        except (pc.SetupError, OSError) as error:
            print(no_fence(project, error))
    return 0


def leave_fence() -> int:
    failed = 0
    for give in (give_back.user_settings, give_back.codex_settings):
        try:
            give()
        except (pc.SetupError, OSError) as error:
            failed += 1
            print(f"에이전트의 내 설정을 되돌리지 못했습니다. {error}", file=sys.stderr)
    if not failed:
        pc.GIVEN.unlink(missing_ok=True)
        pc.ADDED.unlink(missing_ok=True)
    return failed


def main() -> int:
    failed = 0
    if pc.light():
        failed = leave_fence()
    elif not pc.only_projects():
        leave_only_projects()
    for record in sorted((pc.PRIVATE / "projects").glob("*/here.json")):
        here = json.loads(record.read_text(encoding="utf-8"))
        repo = Path(here["repo"])
        if not (repo / set_up_project.RECORD).is_file():
            continue  # moved or deleted since
        options = [] if here["isolated"] else ["--not-isolated"]
        try:
            set_up_project.run(set_up_project.parse([str(repo), "--yes", "--no-shortcut", *options]))
        except pc.SetupError as error:
            failed += 1
            print(f"이 프로젝트는 다시 준비하지 못했습니다: {repo}\n{error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the install script reads this; Windows would use its own code page
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit({"--without-fence": name_projects, "--fence": give_fence}.get("".join(sys.argv[1:]), main)())
