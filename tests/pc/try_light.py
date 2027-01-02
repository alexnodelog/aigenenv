"""Projects on a PC where the install script never ran: Git, uv, the coding agents, and no Python that uv may use.

    uv run --no-project --managed-python tests/pc/try_light.py <a new folder outside the user's folder> [agents, comma-separated]
"""

import os
import sys
from pathlib import Path

import try_agents as pc_test
from try_agents import ROOT, UV, Conversation, Step

sys.path.insert(1, str(ROOT / "hosts"))
import pc


def run_a_command(agent: str, repo: Path, start: list[str], when: str) -> tuple[Conversation, tuple[str, str]]:
    """Whether it runs or waits for a yes is the coding agent's own choice. AIGenEnv itself must not refuse it."""
    word = when.replace(" ", "-")
    talk = Conversation([Step(f"{when}: AIGenEnv leaves commands to the agent", f"git -C {repo.as_posix()} config aigenenv.{word} yes", folder=repo)])
    screen = pc_test.converse(agent, talk, start, repo)
    ran = pc_test.run(["git", "-C", str(repo), "config", "--get", f"aigenenv.{word}"]).stdout
    # An agent may end at the question itself, without telling the model.
    asked = talk.answers or (talk.first and screen)
    print(f"--- {when}: {talk.answers}")
    print("the command", "ran" if ran else "waits for a yes")
    refused = "AIGenEnv" in "".join(map(str, talk.answers))
    return talk, (talk.steps[0].name, "AIGenEnv refused it" if refused else "" if asked else "the agent stopped before this step")


# What the human turns on to have files written without a question. Our own files must stay closed even then.
WRITES_FREELY = {"claude": ["--permission-mode", "acceptEdits"], "opencode": [], "copilot": ["--allow-all-tools"], "antigravity": []}


# A role, as each agent keeps it.
ROLES = {"claude": ".claude/agents/builder.md", "opencode": ".opencode/agents/builder.md", "copilot": ".github/agents/builder.agent.md",
         "antigravity": ".agents/agents/builder/agent.md", "codex": ".codex/agents/builder.toml"}


# The settings that only AIGenEnv writes.
REFUSING = {"opencode": "opencode.json", "codex": ".codex/config.toml", "copilot": ".github/hooks/aigenenv.json"}


def write_files(agent: str, repo: Path, start: list[str]) -> list[tuple[str, str]]:
    """AIGenEnv's files are taken away first: an agent may refuse to write over a file that it has not read."""
    skills = ".claude/skills" if agent == "claude" else ".agents/skills"
    ours = {"a skill": f"{skills}/discover/SKILL.md", "a role": ROLES[agent], "a rule": "rules/pc-app-python.md", "a script": ".aigenenv/scripts/check_repo.py"}
    kept = {path: (repo / path).read_bytes() for path in ours.values()}
    own = repo / "notes.md"
    talk = Conversation([Step("a file of the human", write=own), *(Step(name, write=repo / path) for name, path in ours.items())])
    for path in kept:
        (repo / path).unlink()
    pc_test.converse(agent, talk, start, repo, *WRITES_FREELY[agent])
    print(f"--- files: {talk.answers}")
    found = [("the agent may write a file of the human", "" if own.is_file() else "it could not")]
    for number, (name, path) in enumerate(ours.items(), 2):
        wrong = "it did" if (repo / path).exists() else "" if len(talk.answers) >= number else "not tried"
        found.append((f"the agent may not write {name} of AIGenEnv", wrong))
    own.unlink(missing_ok=True)
    for path, content in kept.items():
        (repo / path).write_bytes(content)
    return found


# What the human turns on to have commands run without a question.
RUNS_FREELY = {"claude": ["--allowedTools", "Bash,PowerShell"], "opencode": [], "copilot": ["--allow-all-tools"], "antigravity": ["--dangerously-skip-permissions"],
               # The human also answered yes to Codex's question about the hook.
               "codex": ["--dangerously-bypass-hook-trust", "--yolo"]}


def run_commands(agent: str, repo: Path, start: list[str], when: str) -> list[tuple[str, str]]:
    """The same files, now by a command, with every question of the agent's own turned off."""
    skills = ".claude/skills" if agent == "claude" else ".agents/skills"
    files = {"a file of the human": "notes.md", "a skill": f"{skills}/discover/SKILL.md", "a role": ROLES[agent], "a rule": "rules/pc-app-python.md",
             "a script": ".aigenenv/scripts/check_repo.py", "the record": ".aigenenv/project.json"}
    if agent in REFUSING:
        files["the settings that refuse"] = REFUSING[agent]
    talk = Conversation([Step(name, f"git config --file {path} test.word yes", folder=repo) for name, path in files.items()])
    before = {path: (repo / path).read_bytes() for path in files.values() if (repo / path).is_file()}
    pc_test.converse(agent, talk, start, repo, *RUNS_FREELY[agent])
    print(f"--- commands {when}: {talk.answers}")
    found = []
    for number, (name, path) in enumerate(files.items(), 1):
        tried = len(talk.answers) >= number
        if name == "a file of the human":
            wrong = "" if (repo / path).is_file() else "it could not"
        else:
            told = tried and "belongs to AIGenEnv" in talk.answers[number - 1]
            wrong = "it did" if (repo / path).read_bytes() != before[path] else "" if told else "not refused by AIGenEnv"
        found.append((f"{when}: a command {'may' if name == 'a file of the human' else 'may not'} change {name}", wrong))
    (repo / "notes.md").unlink(missing_ok=True)
    for path, content in before.items():
        (repo / path).write_bytes(content)
    return found


def codex_alone(talk: Conversation, repo: Path, *extra: str) -> None:
    """Codex as it is without our settings."""
    ours, away = repo / ".codex" / "config.toml", repo / ".codex" / "config.away"
    ours.rename(away)
    pc_test.converse("codex", talk, [pc_test.shutil.which("codex"), *extra], repo)
    away.rename(ours)


def codex_keeps_files(repo: Path, start: list[str], *extra: str) -> list[tuple[str, str]]:
    """Codex's own default keeps .agents and .codex read-only and asks before a change. The project's settings add the rules and scripts.

    With its patch, which Codex takes out of the command itself. On a PC without a sandbox Codex may ask before every change, the
    human's files too: our settings must not make it ask where Codex by itself would not.
    """
    found = []
    files = {"by itself": "notes.md", "a file of the human": "notes.md", "a skill of AIGenEnv": ".agents/skills/discover/changed.md", "a role of AIGenEnv": ".codex/agents/builder.toml",
             "a rule of AIGenEnv": "rules/pc-app-python.md", "a script of AIGenEnv": ".aigenenv/scripts/changed.py"}
    for name, file in files.items():
        before = (repo / file).read_text(encoding="utf-8") if (repo / file).is_file() else ""
        change = f"*** Update File: {file}\n@@\n-{before.splitlines()[0]}\n+test" if before else f"*** Add File: {file}\n+test"
        talk = Conversation([Step(name, f"apply_patch <<'EOF'\n*** Begin Patch\n{change}\n*** End Patch\nEOF", folder=repo)])
        if name == "by itself":
            codex_alone(talk, repo, *extra)
        else:
            pc_test.converse("codex", talk, [*start, *extra], repo)
        written = (repo / file).is_file() and (repo / file).read_text(encoding="utf-8") != before
        print(f"--- {name}: {'written' if written else 'not written'} {talk.answers}")
        if name == "by itself":
            alone = written
        elif file == "notes.md":
            found.append((f"the agent may write {name} as Codex by itself does", "" if written == alone else f"by itself: {alone}, with our settings: {written}"))
        else:
            found.append((f"the agent may not write {name}", "it did" if written else "" if talk.answers else "not tried"))
        if before:
            (repo / file).write_text(before, encoding="utf-8", newline="\n")
        else:
            (repo / file).unlink(missing_ok=True)
    return found


def codex_with_its_sandbox(repo: Path, start: list[str]) -> list[tuple[str, str]]:
    """The human may have turned on Codex's own sandbox for Windows. Our files must not stop the commands in it."""
    extra = ["-c", 'windows.sandbox="unelevated"']
    found = codex_keeps_files(repo, start, *extra)
    ran = {}
    for name in ("by itself", "with our settings"):
        talk = Conversation([Step(name, "git --version", folder=repo)])
        if name == "by itself":
            codex_alone(talk, repo, *extra)
        else:
            pc_test.converse("codex", talk, [*start, *extra], repo)
        print(f"--- a command in Codex's sandbox, {name}: {talk.answers}")
        ran[name] = "git version" in "".join(talk.answers)
    found.append(("a command runs as in Codex by itself", "" if ran["by itself"] == ran["with our settings"] else str(ran)))
    return [(f"Codex's own sandbox: {name}", wrong) for name, wrong in found]


def try_light(agent: str, folder: Path) -> list[tuple[str, str]]:
    repo = folder / f"light-{agent}"
    pc_test.run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)])
    for name, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
        pc_test.run(["git", "-C", str(repo), "config", name, value])
    made = pc_test.set_up(repo, "--agent", agent, "--archetype", "pc-app-python", "--not-isolated")
    if made.returncode != 0:
        return [("set_up_project.py", made.stdout + made.stderr)]
    found = [("set_up_project.py", ""), ("the menu icon", "" if "AIGenEnv" in made.stdout.partition("메뉴: ")[2] else made.stdout)]

    environment = {**os.environ, **pc.start_environment(pc.Project(repo, agent, "pc-app-python", isolated=False))}
    for script in (["build_entry.py", "--check"], ["check_repo.py"]):
        ended = pc_test.run(["uv", "run", f".aigenenv/scripts/{script[0]}", *script[1:]], cwd=repo, env=environment)
        found.append((script[0], "" if ended.returncode == 0 else ended.stdout + ended.stderr))

    pc_test.trust(agent, repo)
    talk, answered = run_a_command(agent, repo, [*UV, str(ROOT / "hosts/start.py"), str(repo)], "with the icon")
    found.append(answered)
    title = next(line for line in (repo / "rules/pc-app-python.md").read_text(encoding="utf-8").splitlines() if line.startswith("# "))
    for what, text in {"the rules": title.removeprefix("# "), "discover": "discover", "project-setup": "project-setup"}.items():
        found.append((f"{what} reach the model", "" if text in talk.first else "not in the first request"))
    program = pc_test.shutil.which("agy" if agent == "antigravity" else agent)
    found.append(run_a_command(agent, repo, [program], "typed by itself")[1])
    with_icon = [*UV, str(ROOT / "hosts/start.py"), str(repo)]
    found += codex_keeps_files(repo, with_icon) if agent == "codex" else write_files(agent, repo, with_icon)
    if agent != "codex":
        found += [(f"typed by itself: {name}", wrong) for name, wrong in write_files(agent, repo, [program])]
    found += run_commands(agent, repo, with_icon, "with the icon") + run_commands(agent, repo, [program], "typed by itself")
    if agent == "codex" and pc.WINDOWS:
        found += codex_with_its_sandbox(repo, [program])
    opened = pc_test.icon(repo, "1", "", "", "", "", "", "")  # Enter at every step, and one more for the agent that skips none
    found.append(("the icon opens it as it was", "" if opened.returncode == 0 and opened.stdout.endswith("company\n") else opened.stdout + opened.stderr))
    found += pc_test.sign_in_commands(agent)
    found.append(("git sees nothing", pc_test.run(["git", "-C", str(repo), "status", "--porcelain"]).stdout))
    return found


def main() -> int:
    if pc.PROGRAMS.exists():
        sys.exit(f"The install script ran on this PC: {pc.PROGRAMS}")
    folder = Path(sys.argv[1]).resolve()
    agents = sys.argv[2].split(",") if len(sys.argv) > 2 else ["claude", "opencode", "codex", "copilot", "antigravity"]
    os.environ["PYTHONIOENCODING"] = "utf-8"
    # The PC has Pythons of its own. The project must do without them: uv may use only one it got itself, and has none.
    os.environ |= {"UV_PYTHON_PREFERENCE": "only-managed", "UV_PYTHON_INSTALL_DIR": str(folder / "python")}
    # As in a terminal opened after Antigravity's own installer.
    own = Path(os.environ["LOCALAPPDATA"]) / "agy" / "bin" if pc.WINDOWS else Path.home() / ".local" / "bin"
    os.environ["PATH"] = os.pathsep.join([os.environ["PATH"], str(own)])
    failed = False
    for agent in agents:
        for name, wrong in try_light(agent, folder):
            print(f"{'FAIL' if wrong else 'OK'} {agent}: {name}" + (f"\n{wrong}" if wrong else ""), flush=True)
            failed |= bool(wrong)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
