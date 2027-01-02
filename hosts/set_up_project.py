"""Makes a folder an AIGenEnv project, changes its coding agent, or brings its rules up to date.

The human runs this in a terminal, outside every fence: it writes the files that hold the fence up.

    uv run --no-project <AIGenEnv>/hosts/set_up_project.py <project folder> --agent claude
    uv run --no-project <AIGenEnv>/hosts/set_up_project.py <project folder> --archetype web-python --modules ai-api

What is left out stays as it was. It shows every change and asks once before writing.
"""

import argparse
import difflib
import hashlib
import importlib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

sys.path.insert(1, str(Path(__file__).resolve().parent.parent / "scripts"))

import fence
import local_model
import new_version
import pc
import shortcut
from build_entry import entry_files
from definitions import per_tier, read_definition, read_tiers

HOSTS = {name: importlib.import_module(f"{name}.host") for name in ("claude", "opencode", "codex", "copilot", "antigravity")}
COMMON_SKILLS = ("adr", "ci-setup", "diagnose", "discover", "handoff", "lockfile-conflict", "orchestrate", "try-it")
SKILLS_FOR = {
    "pc-app-python": ("pyside-release",),
    "pc-app-electron": ("electron-release",),
    "web-static": ("static-site-release",),
    "web-python": ("python-web-release",),
    "web-ts": ("next-web-release",),
    "web-api": ("web-api-release",),
    "mobile": ("expo-android-release",),
    "agent-plugin": ("agent-plugin-release",),
    "rag": ("rag-setup", "rag-documents", "rag-eval", "rag-techniques"),
    "docgen": ("docgen-setup", "docgen-writing", "docgen-eval"),
    "institution": ("institution-prep",),
}
ALWAYS_WITH = {"ai-local": "model-fetch", "model-fetch": "ai-local", "rag": "ai-api", "docgen": "ai-api"}
PLACES = {"terminal": "코딩 에이전트 창", "vscode": "VS Code"}
PNPM = ("pc-app-electron", "web-static", "web-ts", "web-api", "mobile")
RECORD = ".aigenenv/project.json"
TIERS = ".aigenenv/model-tiers.local.md"
COMMAND = ".aigenenv/setup-command.local.md"
SETTINGS = "settings.json"  # in the project's private folder
REFERENCE = ".aigenenv/cache/reference"
UV_LINES = 'exclude-newer = "7 days"\ncache-dir = ".aigenenv/cache/uv"\n'
# Claude Code's own file for one PC, and what it was before AIGenEnv.
IGNORED = ["/.claude/settings.local.json*", "/.agents/hooks.json*",
           ".env", ".env.*", "!.env.example", ".aigenenv/cache/", ".aigenenv/*.local.md", ".venv/", "node_modules/", "build/", "dist/",
           "__pycache__/", ".pytest_cache/", ".mypy_cache/", ".ruff_cache/", ".coverage",
           "*.dump", "*.sql.gz", "*.dump.age", "backup-key.txt"]  # a database backup, and the key that opens a locked one
IGNORE_START, IGNORE_END = "# AIGenEnv: made on each PC", "# AIGenEnv: end"


def git(repo: Path, *arguments: str, check: bool = True) -> str:
    result = subprocess.run(["git", "-C", str(repo), *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    if check and result.returncode != 0:
        raise pc.SetupError(f"git {' '.join(arguments)}\n{result.stderr.strip()}")
    return result.stdout.strip()


def read_json(file: Path) -> dict:
    if not file.is_file():
        return {}
    try:
        return json.loads(file.read_text(encoding="utf-8") or "{}")
    except ValueError as error:
        raise pc.SetupError(f"JSON으로 읽을 수 없어 고치지 않았습니다: {file}\n{error}") from error


def load_project(repo: Path) -> pc.Project:
    record = read_json(repo / RECORD)
    if not record:
        raise pc.SetupError(f"AIGenEnv 프로젝트가 아닙니다: {repo}")
    project = pc.Project(repo, record["agent"], record["archetype"], tuple(record["modules"]), record["own_rule"])
    here = read_json(project.private / "here.json")
    return pc.Project(repo, project.agent, project.archetype, project.modules, project.own_rule,
                      here.get("isolated", True), here.get("place", "terminal"), here.get("use", "company"), here.get("model", ""))


def check_folder(repo: Path) -> None:
    if pc.WINDOWS and repo.is_relative_to(pc.HOME.parent):
        raise pc.SetupError(f"Windows에서는 사용자 폴더 아래에 프로젝트를 둘 수 없습니다. C:\\projects\\{repo.name} 처럼 정해 주세요.")
    if repo == pc.AIGENENV or repo.is_relative_to(pc.AIGENENV) or pc.AIGENENV.is_relative_to(repo):
        raise pc.SetupError("AIGenEnv 폴더 안이나 위가 아니라 그 옆에 두세요.")
    if repo.is_dir() and any(repo.iterdir()) and not (repo / ".git").exists():
        raise pc.SetupError(f"비어 있지 않은데 git 저장소가 아닙니다. 새 폴더를 쓰거나 먼저 git으로 관리하세요: {repo}")
    if (repo / ".git").is_file():
        raise pc.SetupError(f"작업용 폴더입니다. 원래 저장소에서 실행하세요: {repo}")


def choose(arguments: argparse.Namespace, repo: Path) -> tuple[pc.Project, str]:
    """The project as it will be, and the coding agent it had."""
    record = read_json(repo / RECORD)
    agent = arguments.agent or record.get("agent")
    if not agent:
        raise pc.SetupError(f"코딩 에이전트를 정해 주세요: --agent {' / '.join(HOSTS)}")
    archetype = arguments.archetype or record.get("archetype", "")
    own_rule = arguments.own_rule or record.get("own_rule", "")
    if arguments.archetype:
        own_rule = ""
    if arguments.own_rule:
        archetype = ""
        if not (repo / "rules" / f"{own_rule}.md").is_file():
            raise pc.SetupError(f"프로젝트의 룰 파일이 없습니다: rules/{own_rule}.md")
    modules = record.get("modules", [])
    if arguments.modules is not None:
        modules = [f"module-{name.removeprefix('module-')}" for name in arguments.modules.split(",") if name]
    for module in list(modules):
        partner = ALWAYS_WITH.get(module.removeprefix("module-"))
        if partner and f"module-{partner}" not in modules:
            modules.append(f"module-{partner}")
    if (archetype or own_rule) and "module-deployment" not in modules:
        modules.append("module-deployment")
    for name in [*([archetype] if archetype else []), *modules]:
        if not (pc.AIGENENV / "rules" / f"{name}.md").is_file():
            raise pc.SetupError(f"그런 룰이 없습니다: {name}")
    reason = fence.problem(agent)
    if reason and not arguments.not_isolated:
        others = [HOSTS[name].NAME for name in HOSTS if not fence.problem(name)]
        raise pc.SetupError(
            f"이 PC에서 {HOSTS[agent].NAME}의 보호를 켤 수 없습니다. {reason}\n"
            f"설치 스크립트를 실행해 고치거나, 보호 없이 룰과 스킬만 쓰려면 --not-isolated 를 붙이세요.\n"
            f"이 PC에서 보호 모드로 쓸 수 있는 에이전트: {', '.join(others) or '없음'}"
        )
    project = pc.Project(repo, agent, archetype, tuple(modules), own_rule, isolated=not (arguments.not_isolated or pc.light()))
    known = record and (project.private / "here.json").is_file()
    now = load_project(repo) if known else project
    use, model = arguments.use or now.use, arguments.pc_model or now.model
    if not known and not arguments.use and not arguments.yes:
        use, model = ask_model(project)
    if use == "only" and not arguments.use and not project.isolated:  # the protection was just turned off
        print(f"{NO_PROMISE}\n이 프로젝트의 AI 모델은 오픈소스 모델로 바뀝니다.")
        use = "pc"
    project = replace(project, use=use, model=model)
    if use != "company":
        check_local(project, arguments)
    asked = known or arguments.yes or project.local  # where it opens is no question for a model on this PC
    return replace(project, place=arguments.place or (now.place if asked else ask_place())), record.get("agent", "")


def check_local(project: pc.Project, arguments: argparse.Namespace) -> None:
    if project.agent not in local_model.AGENTS:
        raise pc.SetupError(f"{HOSTS[project.agent].NAME}에서는 {local_model.USES['company']}만 쓸 수 있습니다. 오픈소스 모델은 지원하지 않습니다.\n"
                            "다른 코딩 에이전트를 고르거나, 이 명령에 --use company 를 붙여 상용 AI 모델로 바꾸세요.")
    if project.use == "only" and not project.isolated:
        raise pc.SetupError(NO_PROMISE)
    if arguments.place == "vscode":
        raise pc.SetupError(NOT_IN_VSCODE)
    if not project.model:
        raise pc.SetupError("어느 오픈소스 모델을 쓸지 정해 주세요: --pc-model <모델 이름>")
    if arguments.use or arguments.pc_model:
        local_model.check(project.model)


NOT_IN_VSCODE = (f"오픈소스 모델을 쓰는 프로젝트는 {PLACES['terminal']}에서만 엽니다. VS Code의 채팅 칸에는 이 설정이 모두 전해지지 않습니다.\n"
                 f"VS Code에서 열려면 먼저 {local_model.CHANGE}에서 상용 AI 모델을 고르세요.")
# Without the fence a command reaches any site, so "only" would be an empty promise.
NO_PROMISE = ("오픈소스 모델 전용은 보호가 있는 프로젝트에서만 쓸 수 있습니다."
              " 보호가 없으면 명령이 어느 사이트에나 접속할 수 있어, 내용이 밖으로 나가지 않는다고 약속할 수 없습니다.")


def ask_number(question: str, answers: list[str], enter: int = 1) -> int:
    """The place of the answer in the list."""
    print(f"\n{question}")
    for number, answer in enumerate(answers, 1):
        print(f"  {number}. {answer}")
    while True:
        answer = input(f"번호 (그냥 Enter: {enter}): ").strip() or str(enter)
        if answer.isascii() and answer.isdigit() and 1 <= int(answer) <= len(answers):
            return int(answer) - 1


def ask_pc_model(models: list[str], last: str) -> str:
    if len(models) == 1:
        return models[0]
    usual = models.index(last) if last in models else 0
    return models[ask_number("어느 오픈소스 모델을 쓸까요?", [f"{model} (전에 쓰던 모델)" if model == last else model for model in models], usual + 1)]


def ask_model(project: pc.Project) -> tuple[str, str]:
    """Asked only where there is a choice: most people have no Ollama and need not hear of it."""
    models = local_model.models() if project.agent in local_model.AGENTS else []
    if not models:
        return "company", ""
    print("\n이 PC에 Ollama로 받은 오픈소스 모델이 있습니다. 무료 한도가 없지만 답의 질은 상용 AI 모델보다 낮고, 코딩 에이전트 창에서만 쓸 수 있습니다.")
    while True:
        use = list(local_model.USES)[ask_number("어느 AI 모델을 쓸까요? 나중에 바꿀 수 있습니다.", list(local_model.ABOUT.values()))]
        if use != "only" or project.isolated:
            return use, "" if use == "company" else ask_pc_model(models, "")
        print(f"\n{NO_PROMISE} 다른 번호를 고르세요.")


def ask_place() -> str:
    print("\n프로젝트 아이콘을 누르면 어느 화면에서 열까요? 나중에 바꿀 수 있습니다.")
    print("  1. 코딩 에이전트 창 (기본): 코딩 에이전트만 있는 창")
    print("  2. VS Code: 파일을 보면서 옆에서 대화 (VS Code와 그 코딩 에이전트의 확장이 있어야 합니다. 매뉴얼 03)")
    while True:
        answer = input("번호 (그냥 Enter: 1): ").strip()
        if answer in ("", "1", "2"):
            return "vscode" if answer == "2" else "terminal"


def change_place(repo: Path, place: str) -> None:
    """Makes the project's icon, which stays the same, open it in the other place. Nothing in the repository changes."""
    project = replace(load_project(repo), place=place)
    if project.local and place == "vscode":
        raise pc.SetupError(NOT_IN_VSCODE)
    write_file(project.private / "here.json", here(project))


def as_text(value: object) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def tier_table(project: pc.Project, previous: str) -> str:
    kept = project.repo / TIERS
    if project.agent == previous and kept.is_file():
        return kept.read_text(encoding="utf-8")
    return (pc.AIGENENV / "hosts" / project.agent / "model-tiers.md").read_text(encoding="utf-8")


def skills_for(project: pc.Project) -> list[str]:
    names = [*COMMON_SKILLS, *SKILLS_FOR.get(project.archetype, ())]
    for module in project.modules:
        names += SKILLS_FOR.get(module.removeprefix("module-"), ())
    return names


def used_from_aigenenv(project: pc.Project) -> list[str]:
    """What of AIGenEnv concerns this project. A folder ends in a slash."""
    return [*project.rules, *(f"skills/{name}/" for name in [*skills_for(project), "project-setup"]), "agents/", "scripts/", "hosts/", "install/",
            *(("institution/", "SECURE_CODING.md") if "module-institution" in project.modules else ())]


def copied_files(project: pc.Project) -> dict[str, str]:
    """Rules, skills and scripts, as they are in AIGenEnv."""
    host = HOSTS[project.agent]
    names = skills_for(project)
    sources = {f"{host.SKILLS}/{file.relative_to(pc.AIGENENV / 'skills').as_posix()}": file
               for name in names for file in sorted((pc.AIGENENV / "skills" / name).rglob("*"))
               if file.is_file() and file.parent.name != "__pycache__"}
    sources |= {f".aigenenv/scripts/{file.name}": file for file in sorted((pc.AIGENENV / "scripts").glob("*.py"))
                if "module-institution" in project.modules or not file.name.startswith("institution_")}
    if "module-institution" in project.modules:
        sources |= {f".aigenenv/{file.relative_to(pc.AIGENENV).as_posix()}": file
                    for file in sorted((pc.AIGENENV / "institution").rglob("*")) if file.is_file() and file.parent.name != "__pycache__"}
        sources["SECURE_CODING.md"] = pc.AIGENENV / "SECURE_CODING.md"
    sources |= {rule: pc.AIGENENV / rule for rule in project.rules if rule != f"rules/{project.own_rule}.md"}
    return {name: file.read_text(encoding="utf-8") for name, file in sources.items()}


def command_file(project: pc.Project) -> str:
    """The skill project-setup shows these to the human; a fenced session cannot find AIGenEnv by itself."""
    script = Path(__file__).resolve().as_posix()
    mode = "" if project.isolated else " --not-isolated"
    if pc.WINDOWS:
        install = (f"$s = '{pc.AIGENENV}'; & ([scriptblock]::Create([IO.File]::ReadAllText(\"$s\\install\\windows.ps1\")))"
                   f" -Source $s -Agents {project.agent} -Tools <tools>")
    else:
        name = "macos.sh" if sys.platform == "darwin" else "linux.sh"
        install = f'bash "{pc.AIGENENV}/install/{name}" --source "{pc.AIGENENV}" --agents {project.agent} --tools <tools>'
    return f"""# Set up, switch or update this project

uv run --no-project "{script}" "{project.repo.as_posix()}"{mode}

# Install more tools on this PC

{install}
"""


def reference_files(project: pc.Project) -> dict[str, str]:
    """What writing the project's own rule needs, until an archetype makes it unnecessary."""
    if project.archetype:
        return {}
    sources = [*sorted((pc.AIGENENV / "rules").glob("*.md")), pc.AIGENENV / "TECH_STACK.md",
               pc.AIGENENV / "skills" / "project-setup" / "project-rule.md"]
    return {f"{REFERENCE}/{file.name}": file.read_text(encoding="utf-8") for file in sources}


def local_files(project: pc.Project, tiers: str) -> dict[str, str]:
    """Files that hold this PC's paths or models. Not committed."""
    host = HOSTS[project.agent]
    files = {TIERS: tiers, COMMAND: command_file(project), **reference_files(project)}
    files |= {name: as_text(value) for name, value in host.files(project).items()}
    if not project.isolated:
        # The install script gives every agent of the PC this skill. Without the script it comes with the project.
        files |= {f"{host.SKILLS}/project-setup/{file.name}": file.read_text(encoding="utf-8")
                  for file in sorted((pc.AIGENENV / "skills" / "project-setup").glob("*.md"))}
    if host.MODEL_PER_FILE:
        models = read_tiers(tiers)
        if project.local:  # every tier runs on the session's model; the human's table stays for later
            models = dict.fromkeys(models, "")
        for source in sorted((pc.AIGENENV / "agents").glob("*.md")):
            for definition in per_tier(read_definition(source), models):
                name, text = host.agent_file(definition, project)
                files[name] = text
    return files


def ignore_file(repo: Path, local: list[str]) -> str:
    file = repo / ".gitignore"
    text = file.read_text(encoding="utf-8") if file.is_file() else ""
    before, _, rest = text.partition(f"{IGNORE_START}\n")
    after = rest.partition(f"{IGNORE_END}\n")[2]
    present = {*before.splitlines(), *after.splitlines()}
    lines = [line for line in [*IGNORED, *(f"/{name}" for name in local if not name.startswith((TIERS, COMMAND, REFERENCE)))] if line not in present]
    if before and not before.endswith("\n"):
        before += "\n"
    return before + "\n".join([IGNORE_START, *lines, IGNORE_END]) + "\n" + after


def package_settings(project: pc.Project) -> dict[str, str]:
    """A newly published package version waits 7 days before a project uses it.

    uv keeps its downloads in the project: a VS Code panel does not get our start command's environment, and on Windows
    the fence lets uv write to no other place.
    """
    files = {}
    repo = project.repo
    if project.archetype in PNPM:
        file = repo / "pnpm-workspace.yaml"
        text = file.read_text(encoding="utf-8") if file.is_file() else ""
        if not re.search(r"^minimumReleaseAge:", text, flags=re.MULTILINE):
            files[file.name] = f"{text.rstrip()}\nminimumReleaseAge: 10080 # minutes, 7 days\n".lstrip()
    if project.archetype in ("pc-app-python", "web-python"):
        file = repo / "pyproject.toml"
        if not file.is_file():
            name = re.sub(r"[^a-z0-9]+", "-", repo.name.lower()).strip("-") or "app"
            files[file.name] = f'[project]\nname = "{name}"\nversion = "0.1.0"\nrequires-python = ">=3.12"\n\n[tool.uv]\n{UV_LINES}'
        else:
            text = file.read_text(encoding="utf-8")
            missing = [line for line in UV_LINES.splitlines(keepends=True) if line.split(" =")[0] not in text]
            if missing:
                lines = "".join(["[tool.uv]\n", *missing])
                files[file.name] = text.replace("[tool.uv]\n", lines, 1) if "[tool.uv]\n" in text else f"{text.rstrip()}\n\n{lines}"
    return files


def editor_settings(project: pc.Project) -> dict[str, str]:
    """Turns VS Code's own chat off in the project. One of its modes, Local, obeys no fence and no hook of ours.

    Without the fence there is nothing to obey, and the chat stays as the human has it.
    That chat is also Copilot's panel. window.py opens a window where it is on, with the project's fence and without Local.
    """
    file = project.repo / ".vscode" / "settings.json"
    text = file.read_text(encoding="utf-8") if file.is_file() else ""
    if not project.isolated:
        # After a time with the fence our line goes again. Without that time the line is the human's.
        had_fence = read_json(project.private / "here.json").get("isolated")
        return {".vscode/settings.json": re.sub(r'\n  "chat\.disableAIFeatures": true,?(?=\n)', "", text, count=1)} if had_fence and text else {}
    if '"chat.disableAIFeatures"' in text:
        return {}  # already there, or the human decided otherwise
    line = '  "chat.disableAIFeatures": true'
    # The file may hold comments, so the line goes in as text, after the first brace outside a comment.
    start = re.match(r"(?:\s|//[^\n]*|/\*.*?\*/)*\{", text, flags=re.DOTALL)
    if text.strip() and not start:
        raise pc.SetupError(f"VS Code 설정 파일을 읽을 수 없어 고치지 않았습니다: {file}")
    rest = text[start.end():] if start else "\n}\n"
    comma = "" if re.fullmatch(r"(?:\s|//[^\n]*|/\*.*?\*/)*\}\s*", rest, flags=re.DOTALL) else ","
    return {".vscode/settings.json": (text[:start.end()] if start else "{") + f"\n{line}{comma}{rest}"}


def committed_files(project: pc.Project, local: list[str]) -> dict[str, str]:
    repo, host = project.repo, HOSTS[project.agent]
    files = copied_files(project)
    entry = repo / ".aigenenv" / "entry.md"
    files[".aigenenv/entry.md"] = (
        entry.read_text(encoding="utf-8") if entry.is_file()
        else (pc.AIGENENV / "hosts" / "entry.md").read_text(encoding="utf-8").replace("{name}", repo.name)
    )
    for source in sorted((pc.AIGENENV / "agents").glob("*.md")):
        name, text = host.agent_file(read_definition(source), project)
        files[name] = text
    files |= package_settings(project)
    files |= editor_settings(project)
    files[".gitignore"] = ignore_file(repo, local)
    return files


def with_entry_and_record(project: pc.Project, files: dict[str, str]) -> dict[str, str]:
    own = project.repo / "rules" / f"{project.own_rule}.md"
    texts = files | ({f"rules/{project.own_rule}.md": own.read_text(encoding="utf-8")} if project.own_rule else {})
    entry = entry_files(texts, project.agent, project.rules)
    files = files | entry
    record = {
        "agent": project.agent, "archetype": project.archetype, "modules": list(project.modules),
        "own_rule": project.own_rule, "rules": project.rules,
        "aigenenv_commit": git(pc.AIGENENV, "rev-parse", "HEAD", check=False) or "unknown",
        "files": {name: digest(text) for name, text in sorted(files.items()) if name not in NOT_OURS and name not in entry},
        "made_from_entry": sorted(entry),
    }
    return files | {RECORD: as_text(record)}


# The project's own files, to which only a few lines are added.
NOT_OURS = (".gitignore", ".vscode/settings.json", ".aigenenv/entry.md", "pyproject.toml", "pnpm-workspace.yaml")


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def on_disk(file: Path) -> str | None:
    return file.read_text(encoding="utf-8") if file.is_file() else None


def merge(own: object, ours: object) -> object:
    """Ours is added to what the human had: lists grow, other values of ours win."""
    if isinstance(own, dict) and isinstance(ours, dict):
        return own | {name: merge(own.get(name), value) for name, value in ours.items()}
    if isinstance(own, list) and isinstance(ours, list):
        return own + [value for value in ours if value not in own]
    return ours


def take_out(own: object, ours: object, before: object) -> object:
    """What set_up_project.merge added goes, what it replaced comes back, and what the human added since stays."""
    if isinstance(own, dict) and isinstance(ours, dict):
        old = before if isinstance(before, dict) else {}
        kept = {name: take_out(value, ours[name], old.get(name)) if name in ours else value for name, value in own.items()}
        return {name: value for name, value in kept.items() if value is not None} or before
    if isinstance(own, list) and isinstance(ours, list):
        old = before if isinstance(before, list) else []
        return [value for value in own if value not in ours or value in old] or before
    return before if own == ours else own


def old_environments(project: pc.Project) -> list[Path]:
    """Python environments made with a Python in the user's own folder, which the fence closes: in it uv would run nothing."""
    found = []
    for file in [project.repo / ".venv" / "pyvenv.cfg", *project.worktrees.glob("*/.venv/pyvenv.cfg")]:
        made_with = re.search(r"^home\s*=\s*(.+?)\s*$", on_disk(file) or "", flags=re.MULTILINE)
        if made_with and Path(made_with[1]).is_relative_to(pc.HOME):
            found.append(file.parent)
    return found


def here(project: pc.Project) -> str:
    """What only this PC knows of the project."""
    return as_text({"repo": str(project.repo), "isolated": project.isolated, "place": project.place, **({"use": project.use, "model": project.model} if project.model else {})})


def settings_made(project: pc.Project) -> str:
    """What the agent's settings hold of ours, for changed.py. They are not committed, and a newer AIGenEnv would make others."""
    host, repo = HOSTS[project.agent], project.repo
    whole = {repo / name: value for name, value in host.files(project).items()} | host.private_files(project)
    return as_text({"whole": {str(path): as_text(value) for path, value in whole.items()},
                    "added": {str(path): value for path, value in host.user_files(project).items()}})


def added_without_fence(project: pc.Project) -> dict:
    """What the project got in the human's own files while it had no fence. With the fence it goes again."""
    return read_json(project.private / SETTINGS).get("added", {})


def of_the_other_kind(project: pc.Project) -> dict:
    """Path → what a set-up with the fence, or without it, left there and this one does not want."""
    if project.isolated:
        return added_without_fence(project)
    if not read_json(project.private / "here.json").get("isolated") or not (project.repo / RECORD).is_file():
        return {}
    before = load_project(project.repo)
    return {str(project.repo / name): value for name, value in HOSTS[before.agent].files(before).items() if isinstance(value, dict)}


def outside_files(project: pc.Project) -> dict[Path, str]:
    """This person's settings and this project's private files, neither in the repository."""
    host = HOSTS[project.agent]
    files = {path: as_text(value) for path, value in host.private_files(project).items()}
    files[project.private / "here.json"] = here(project)
    if not project.isolated:
        files[project.private / SETTINGS] = settings_made(project)
    old = of_the_other_kind(project)
    for path, ours in host.user_files(project).items():
        files[path] = as_text(merge(take_out(read_json(path), old.get(str(path), {}), {}) or {}, ours))
    if project.agent == "codex" and project.isolated:
        path, text = host.user_text(project, on_disk(pc.HOME / ".codex" / "config.toml") or "")
        files[path] = text
    return files


class Plan:
    """Every file this run writes or removes, compared with what is there now."""

    def __init__(self, project: pc.Project, previous: str) -> None:
        self.project = project
        repo = project.repo
        tiers = tier_table(project, previous)
        self.local = local_files(project, tiers)
        self.committed = with_entry_and_record(project, committed_files(project, list(self.local)))
        self.outside = outside_files(project)
        record = read_json(repo / RECORD)
        self.known = record.get("files", {})
        self.ours = [*self.known, *record.get("made_from_entry", [])]
        old_local = local_files(load_project(repo), on_disk(repo / TIERS) or "") if record else {}
        wanted = {**self.committed, **self.local}
        self.removed = [name for name in [*self.ours, *old_local] if name not in wanted and (repo / name).is_file()]
        self.changed = {name: text for name, text in wanted.items() if on_disk(repo / name) != text}
        self.changed_outside = {path: text for path, text in self.outside.items() if on_disk(path) != text}
        self.replaced = [name for name in HOSTS[project.agent].files(project) if name in self.changed and name not in old_local and self.holds_own(name)]

    def holds_own(self, name: str) -> bool:
        """Whether the human has settings where ours go, besides what we added there ourselves."""
        file = self.project.repo / name
        ours = added_without_fence(self.project).get(str(file))
        return file.is_file() and not (ours and not take_out(read_json(file), ours, {}))

    def edited_by_hand(self) -> list[str]:
        names = [name for name in [*self.changed, *self.removed] if name in self.known]
        texts = {name: on_disk(self.project.repo / name) for name in names}
        return [name for name, text in texts.items() if text is not None and digest(text) != self.known[name]]

    def in_the_way(self) -> list[str]:
        """Files of the human's own at a path we need: never overwritten."""
        repo = self.project.repo
        return [name for name in self.changed
                if name not in self.ours and name not in NOT_OURS and name not in self.local and name != RECORD and (repo / name).is_file()]

    def show(self) -> None:
        repo, project = self.project.repo, self.project
        print(f"프로젝트: {repo}")
        print(f"코딩 에이전트: {HOSTS[project.agent].NAME} ({'보호 모드' if project.isolated else '보호 없음: 룰과 스킬만 넣고, 승인과 차단은 이 에이전트의 내 설정을 따름'})")
        if project.model:
            print(f"AI 모델: {local_model.USES[project.use]}{f', {project.local}' if project.local else ''}")
        print(f"여는 화면: {PLACES[project.opens_in]}")
        print(f"룰: {', '.join(project.rules)}")
        print(f"명령이 접속할 수 있는 사이트: {', '.join(project.sites)}\n")
        rows: dict[tuple[str, str], int] = {}
        for name in self.changed:
            action = "고침" if (repo / name).is_file() else "새로 만듦"
            rows[group(name), action] = rows.get((group(name), action), 0) + 1
        for name in self.removed:
            rows[group(name), "지움"] = rows.get((group(name), "지움"), 0) + 1
        # A Korean letter takes two places on the screen, and two bytes in this encoding.
        pad = {action: action + " " * (10 - len(action.encode("cp949"))) for action in ("새로 만듦", "고침", "지움")}
        for (kind, action), count in rows.items():
            print(f"  {pad[action]} {count:>3}개  {kind}")
        for path in self.changed_outside:
            print(f"  {pad['고침' if path.is_file() else '새로 만듦']}    PC  {path}")
        self.show_edited()

    def show_edited(self) -> None:
        edited = self.edited_by_hand()
        if edited:
            print("\n주의: 아래 파일은 준비 뒤에 고친 흔적이 있고, AIGenEnv의 내용으로 바뀝니다. 고친 내용은 git 기록에 남아 있습니다.")
            print("".join(f"  {name}\n" for name in edited), end="")

    def show_differences(self) -> None:
        for name, text in self.changed.items():
            before = on_disk(self.project.repo / name) or ""
            print("".join(difflib.unified_diff(before.splitlines(True), text.splitlines(True), name, name)))

    def write(self) -> None:
        repo = self.project.repo
        for number, folder in enumerate(old_environments(self.project) if self.project.isolated else []):
            # Moved first: if a program still uses it, this fails before anything is changed. uv makes it again from uv.lock.
            away = repo / ".aigenenv" / "cache" / f"old-venv-{number}"
            shutil.rmtree(away, ignore_errors=True)
            away.parent.mkdir(parents=True, exist_ok=True)
            folder.rename(away)
            shutil.rmtree(away, ignore_errors=True)
        for name in self.replaced:
            kept = self.project.private / "before" / name
            write_file(kept, on_disk(repo / name) or "")
            print(f"직접 만든 설정을 AIGenEnv의 설정으로 바꿉니다. 전의 내용은 여기에 두었습니다: {kept}")
        for name in self.removed:
            (repo / name).unlink()
            remove_empty_folders((repo / name).parent, repo)
        for name, text in self.changed.items():
            write_file(repo / name, text)
        given = read_json(pc.GIVEN)
        for path, text in self.changed_outside.items():
            backup = path.with_name(f"{path.name}.before-aigenenv")
            # Once ours are in it, for an earlier project or by the install script, the file is no longer as it was before.
            as_before = str(path) not in given and HOSTS["codex"].MARK not in (on_disk(path) or "")
            if path.is_file() and as_before and pc.PRIVATE not in path.parents and not backup.exists():
                backup.write_bytes(path.read_bytes())
            write_file(path, text)
        if self.project.isolated:
            # Else changed.py would take the fence's settings for a change, and offer those without it.
            for name in (SETTINGS, "changed.json"):
                (self.project.private / name).unlink(missing_ok=True)
        ours = {str(path): value for path, value in HOSTS[self.project.agent].user_files(self.project).items()}
        for record in [pc.GIVEN, *([pc.ADDED] if pc.only_projects() else [])]:
            write_file(record, as_text(merge(read_json(record), ours)))
        for folder in (self.project.temporary, pc.COMMAND_LOG):
            folder.mkdir(parents=True, exist_ok=True)


def group(name: str) -> str:
    if name.endswith("SKILL.md") or "/skills/" in name:
        return "스킬"
    if "/agents/" in name:
        return "역할별 에이전트 정의"
    if name == "GLOBAL_RULES.md" or "rules/" in name:
        return "룰"
    if name.startswith(".aigenenv/scripts/"):
        return "점검 스크립트"
    if name.startswith(".aigenenv/institution/") or name == "SECURE_CODING.md":
        return "기관 도입 문서 양식과 점검 기준"
    if name.startswith(REFERENCE):
        return "프로젝트 룰을 쓸 때 보는 자료"
    return name


def write_file(file: Path, text: str) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8", newline="\n")


def remove_empty_folders(folder: Path, repo: Path) -> None:
    while folder != repo and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


def set_author(repo: Path) -> None:
    """A fenced command may be unable to read the human's own git settings, so the author goes in the repository."""
    for name, question in (("user.name", "커밋에 적을 이름"), ("user.email", "커밋에 적을 이메일")):
        if git(repo, "config", "--local", name, check=False):
            continue
        value = git(repo, "config", name, check=False) or input(f"{question}: ").strip()
        if not value:
            raise pc.SetupError(f"{question}이(가) 필요합니다.")
        git(repo, "config", "--local", name, value)


def commit(plan: Plan, previous: str) -> None:
    repo, project = plan.project.repo, plan.project
    names = [name for name in [*plan.changed, *plan.removed] if name in plan.committed or name in plan.ours]
    # git refuses to add a file that the human's own .gitignore leaves out, as many do with .vscode/.
    names = [name for name in names if name not in NOT_OURS or not git(repo, "check-ignore", name, check=False)]
    if not names:
        return
    git(repo, "add", "--all", "--", *names)
    if not git(repo, "diff", "--cached", "--name-only", "--", *names):
        return
    if previous and previous != project.agent:
        message = f"chore: switch coding agent from {previous} to {project.agent}"
    elif previous:
        message = "chore: update AIGenEnv rules, skills and scripts"
    else:
        message = "chore: set up AIGenEnv"
    git(repo, "commit", "--quiet", "-m", message, "--", *names)
    print(f"커밋함: {git(repo, 'log', '-1', '--format=%h %s')}")


def log(plan: Plan) -> None:
    now = datetime.now().astimezone()
    lines = [f"{now.isoformat(timespec='seconds')} set_up_project {plan.project.repo} agent={plan.project.agent} isolated={plan.project.isolated}"]
    lines += [f"  written {name}" for name in plan.changed] + [f"  removed {name}" for name in plan.removed]
    lines += [f"  written {path}" for path in plan.changed_outside]
    pc.PRIVATE.mkdir(exist_ok=True)
    with (pc.PRIVATE / f"install-{now:%Y-%m-%d}.log").open("a", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")


def confirm(plan: Plan) -> bool:
    question = "이대로 바꿀까요?" if plan.project.repo.exists() else "이대로 만들까요?"
    while True:
        answer = input(f"\n{question} (y: 예 / n: 아니오 / d: 바뀌는 내용 보기) ").strip().lower()
        if answer == "d":
            plan.show_differences()
        elif answer in ("y", "n"):
            return answer == "y"


def run(arguments: argparse.Namespace, brief: bool = False) -> bool:
    """Whether the project is ready. Brief: the project's own icon asks, has said what changes, and opens the project next."""
    repo = Path(arguments.project).expanduser().resolve()
    check_folder(repo)
    project, previous = choose(arguments, repo)
    if not arguments.yes:
        new_version.offer(used_from_aigenenv(project))
    before = load_project(repo) if previous else project
    plan = Plan(project, previous)
    in_the_way = plan.in_the_way()
    if in_the_way:
        raise pc.SetupError("이미 있는 파일과 겹쳐서 아무것도 바꾸지 않았습니다. 옮기거나 이름을 바꾼 뒤 다시 하세요: " + ", ".join(in_the_way))
    if (repo / ".git").exists():
        dirty = git(repo, "status", "--porcelain", "--", *plan.ours, *NOT_OURS)
        if dirty:
            raise pc.SetupError(f"커밋하지 않은 변경이 있습니다. 먼저 커밋하거나 되돌리세요.\n{dirty}")
    if brief:
        plan.show_edited()
    else:
        plan.show()
    if not brief and previous and previous != project.agent:
        print(f"\n{HOSTS[previous].NAME}에서 {HOSTS[project.agent].NAME}(으)로 바꿉니다. 앞 에이전트의 창을 먼저 닫으세요.")
    if not arguments.yes and not confirm(plan):
        print("아무것도 바꾸지 않았습니다.")
        return False
    repo.mkdir(parents=True, exist_ok=True)
    if not (repo / ".git").exists():
        git(repo, "init", "--quiet", "--initial-branch=main")
    set_author(repo)
    plan.write()
    commit(plan, previous)
    log(plan)
    if brief:
        return True
    if not arguments.no_shortcut:
        print(f"바로가기: {shortcut.make(project)}")
        if not pc.PROGRAMS.exists():  # the install script, which makes this icon, never ran here
            print(f"메뉴: {shortcut.make_menu()}")
    print("준비가 끝났습니다. 바탕 화면의 프로젝트 아이콘을 두 번 눌러 시작하세요.")
    if text := about_change(before, project):
        print(text)
    if project.opens_in == "vscode":
        print(f"VS Code에 {HOSTS[project.agent].NAME} 확장이 없으면 먼저 설치하세요(매뉴얼 03).")
    return True


def about_change(before: pc.Project, now: pc.Project) -> str:
    """The one line the human should read when another agent or model answers from now on."""
    if now.only and not before.only:
        return "전에 상용 AI 모델로 보낸 내용은 되돌릴 수 없습니다."
    if before.only and not now.local:
        return "이제 파일과 대화가 상용 AI 모델의 회사 서버로 갑니다. 새 대화로 시작하세요."
    if before.only and not now.only:
        return "이제 상용 AI 모델로도 바꿀 수 있는 상태입니다."
    if (before.agent, before.local) != (now.agent, now.local):
        return '프로젝트가 열리면 "이어서 하자"라고 말하세요. 파일과 기록은 그대로 이어집니다.'
    return ""


def parse(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    parser.add_argument("--agent", choices=list(HOSTS))
    chosen = parser.add_mutually_exclusive_group()
    chosen.add_argument("--archetype")
    chosen.add_argument("--own-rule", help="a project with no archetype: the name of its rules/<name>.md")
    parser.add_argument("--modules", help="comma-separated, for example ai-api,rag; an empty value removes them")
    parser.add_argument("--not-isolated", action="store_true", help="only the rules and skills: approvals and limits are the coding agent's own")
    parser.add_argument("--place", choices=list(PLACES), help="where the desktop icon opens the project; asked once when left out")
    parser.add_argument("--use", choices=list(local_model.USES), help="which model answers: a company's, one on this PC (pc), or only one on this PC, with nothing sent to a company's AI (only)")
    parser.add_argument("--pc-model", metavar="MODEL", help="the model of Ollama's on this PC; remembered when left out")
    parser.add_argument("--yes", action="store_true", help="write without asking")
    parser.add_argument("--no-shortcut", action="store_true")
    return parser.parse_args(arguments)


if __name__ == "__main__":
    try:
        run(parse(sys.argv[1:]))
    except pc.SetupError as error:
        sys.exit(f"오류: {error}")
