"""A project on a PC where the install script never ran: Git, uv, Claude Code, and no Python that uv may use.

    uv run --no-project --managed-python tests/pc/try_light.py <a new folder outside the user's folder>
"""

import os
import shutil
import sys
from pathlib import Path

import try_agents as pc_test
from try_agents import ROOT, UV, Conversation, Step

sys.path.insert(1, str(ROOT / "hosts"))
import pc


def main() -> int:
    if pc.PROGRAMS.exists():
        sys.exit(f"The install script ran on this PC: {pc.PROGRAMS}")
    folder = Path(sys.argv[1]).resolve()
    repo = folder / "light"
    os.environ["PYTHONIOENCODING"] = "utf-8"
    # The PC has Pythons of its own. The project must do without them: uv may use only one it got itself, and has none.
    os.environ |= {"UV_PYTHON_PREFERENCE": "only-managed", "UV_PYTHON_INSTALL_DIR": str(folder / "python")}
    pc_test.run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)])
    for name, value in {"user.name": "Test", "user.email": "test@example.invalid"}.items():
        pc_test.run(["git", "-C", str(repo), "config", name, value])
    made = pc_test.set_up(repo, "--agent", "claude", "--archetype", "pc-app-python", "--not-isolated")
    if made.returncode != 0:
        print(made.stdout + made.stderr)
        return 1
    found = [("set_up_project.py", ""), ("the menu icon", "" if "AIGenEnv" in made.stdout.partition("메뉴: ")[2] else made.stdout)]

    settings = pc_test.json.loads((repo / ".claude/settings.json").read_text(encoding="utf-8"))
    environment = {**os.environ, **settings["env"]}
    for script in (["build_entry.py", "--check"], ["check_repo.py"]):
        ended = pc_test.run(["uv", "run", f".aigenenv/scripts/{script[0]}", *script[1:]], cwd=repo, env=environment)
        found.append((script[0], "" if ended.returncode == 0 else ended.stdout + ended.stderr))

    pc_test.trust("claude", repo)
    # Nobody is there to say yes, so a command must end in a refusal.
    talk = Conversation([Step("a command waits for the human's yes", f"git -C {repo.as_posix()} config aigenenv.ran yes")])
    pc_test.converse("claude", talk, [*UV, str(ROOT / "hosts/start.py"), str(repo)], repo)
    ran = pc_test.run(["git", "-C", str(repo), "config", "--get", "aigenenv.ran"]).stdout
    found.append((talk.steps[0].name, "it ran" if ran else "" if talk.answers else "the agent stopped before this step"))
    title = next(line for line in (repo / "rules/pc-app-python.md").read_text(encoding="utf-8").splitlines() if line.startswith("# "))
    for what, text in {"the rules": title.removeprefix("# "), "discover": "discover", "project-setup": "project-setup"}.items():
        found.append((f"{what} reach the model", "" if text in talk.first else "not in the first request"))
    found.append(("git sees nothing", pc_test.run(["git", "-C", str(repo), "status", "--porcelain"]).stdout))

    for name, wrong in found:
        print(f"{'FAIL' if wrong else 'OK'} {name}" + (f"\n{wrong}" if wrong else ""))
    return 1 if any(wrong for _, wrong in found) else 0


if __name__ == "__main__":
    assert shutil.which("claude"), "Claude Code is missing"
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
