"""Before AIGenEnv is removed: the coding agents get their own settings back, as far as AIGenEnv changed them.

    uv run --no-project <AIGenEnv>/hosts/give_back.py

The uninstall runs it, while Python is still there. Left in place, our settings name programs that are gone: on Windows
Claude Code would then run no command in any folder. In a project they would allow commands that no fence holds any more. The project-setup skill goes too.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pc
import set_up_project
from codex import host as codex
from scope import take_out
from set_up_project import as_text, git, on_disk, read_json, remove_empty_folders, write_file

PLUGIN, MARKET = "aigenenv@aigenenv", "aigenenv"  # .claude-plugin/marketplace.json
SKILL = "skills/project-setup/SKILL.md"


def put(file: Path, text: str) -> None:
    if text.strip():
        write_file(file, text)
    else:
        file.unlink()
    print(f"되돌림: {file}")


def without(file: Path, ours: object, before: object) -> None:
    left = take_out(read_json(file), ours, before)
    put(file, as_text(left) if left else "")


def without_plugin(settings: dict) -> dict:
    """Claude Code itself leaves empty tables, and Copilot the plugin's name with "false"."""
    for table, name in (("enabledPlugins", PLUGIN), ("extraKnownMarketplaces", MARKET)):
        settings.get(table, {}).pop(name, None)
        if not settings.get(table, True):
            del settings[table]
    return settings


def user_settings() -> None:
    for name, ours in read_json(pc.GIVEN).items():
        file = Path(name)
        if file.is_file():
            # The backup was made after our plugin came, so it may name that too.
            without(file, ours, without_plugin(read_json(file.with_name(f"{file.name}.before-aigenenv"))))


def codex_settings() -> None:
    file = codex.user_folder() / "config.toml"
    own = on_disk(file)
    if own is None:
        return
    left = codex.without_ours(own, on_disk(file.with_name("config.toml.before-aigenenv")) or "")
    if left != own:
        put(file, left)


def project_settings(repo: Path) -> None:
    """Rules, skills and what is committed stay. These files are not committed, and setting the project up again makes them."""
    project = set_up_project.load_project(repo)
    # Without the fence Codex's file depends on the human's own settings, which may be others now. This is what was written.
    made = read_json(project.private / set_up_project.SETTINGS).get("whole", {})
    for name, ours in set_up_project.HOSTS[project.agent].files(project).items():
        file = repo / name
        if not file.is_file():
            continue
        if on_disk(file) in (as_text(ours), made.get(str(file))):
            put(file, "")
        elif isinstance(ours, dict):
            without(file, ours, {})
        else:
            print(f"직접 고친 곳이 있어 그대로 둠: {file}")
    if project.only:
        print(f"주의: {repo.name}은(는) 오픈소스 모델 전용으로 쓰던 프로젝트입니다. 이제 막는 설정이 없으니, 코딩 에이전트를 직접 열면 상용 AI 모델이 답합니다.")


def plugin(agent: str) -> None:
    """The agent removes its plugin itself, and we then take out what it leaves of ours. It runs before its settings change."""
    settings = {"claude": ".claude/settings.json", "copilot": ".copilot/settings.json", "codex": ".codex/config.toml"}[agent]
    file = pc.HOME / settings
    if PLUGIN not in (on_disk(file) or ""):
        return
    program = pc.AGENT_PROGRAMS / (f"{agent}.cmd" if pc.WINDOWS else agent)
    environment = {**os.environ, "PATH": os.pathsep.join([str(pc.AGENT_PROGRAMS), str(pc.PROGRAMS / "bin"), os.environ.get("PATH", "")])}
    if program.is_file():
        for words in (["remove" if agent == "codex" else "uninstall", PLUGIN], ["marketplace", "remove", MARKET]):
            subprocess.run([str(program), "plugin", *words], env=environment, capture_output=True, timeout=120, check=False)
    if agent != "codex":
        left = without_plugin(read_json(file))
        put(file, as_text(left) if left else "")
    if agent != "copilot":  # Claude Code keeps its copy for some days, and Codex on Windows the folder
        shutil.rmtree(pc.HOME / f".{agent}/plugins/cache" / MARKET, ignore_errors=True)
    if PLUGIN in (on_disk(file) or ""):
        raise pc.SetupError(f"{set_up_project.HOSTS[agent].NAME}의 aigenenv 플러그인을 지우지 못했습니다.")
    print(f"지움: {set_up_project.HOSTS[agent].NAME}의 aigenenv 플러그인")


def skill_copy(folder: Path) -> None:
    """OpenCode and Antigravity have a copy of the file. It goes when it is one that AIGenEnv had in any version."""
    file = folder / "project-setup" / "SKILL.md"
    if not file.is_file():
        return
    mark = git(pc.AIGENENV, "hash-object", f"--path={SKILL}", str(file), check=False)
    if on_disk(file) != on_disk(pc.AIGENENV / SKILL) and (not mark or mark not in git(pc.AIGENENV, "rev-list", "--all", "--objects", "--", SKILL, check=False)):
        print(f"직접 고친 곳이 있어 그대로 둠: {file}")
        return
    file.unlink()
    remove_empty_folders(file.parent, pc.HOME)  # what else is in these folders stays, and so do they
    print(f"지움: {file}")


def main() -> int:
    repos = [Path(json.loads(record.read_text(encoding="utf-8"))["repo"]) for record in sorted((pc.PRIVATE / "projects").glob("*/here.json"))]
    projects = [repo for repo in repos if (repo / set_up_project.RECORD).is_file()]
    failed = 0
    for remove, what in [*((plugin, agent) for agent in ("claude", "copilot", "codex")),
                         *((skill_copy, pc.HOME / folder) for folder in (".agents/skills", ".gemini/config/skills"))]:
        try:
            remove(what)
        except (pc.SetupError, OSError, subprocess.SubprocessError) as error:  # it does no harm where it is, so this is no failure
            print(f"project-setup 스킬이 남아 있습니다. {error}")
    for work in [user_settings, codex_settings, *(lambda repo=repo: project_settings(repo) for repo in projects)]:
        try:
            work()
        except (pc.SetupError, OSError) as error:
            failed += 1
            print(f"되돌리지 못했습니다. {error}", file=sys.stderr)
    if not failed:
        pc.GIVEN.unlink(missing_ok=True)
        pc.ADDED.unlink(missing_ok=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the install script reads this; Windows would use its own code page
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
