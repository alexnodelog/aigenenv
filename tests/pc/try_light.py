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
