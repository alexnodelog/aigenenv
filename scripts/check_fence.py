# /// script
# requires-python = ">=3.12"
# ///
"""Run by the coding agent: says whether its commands really are inside the fence.

    uv run .aigenenv/scripts/check_fence.py
    uv run .aigenenv/scripts/check_fence.py --site

It tries what the fence must refuse and what work needs, and leaves nothing behind. Codex ends the whole
command when it refuses a site, so there the first line leaves that out and asks for the second.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

GUARDED = {
    "claude": [".claude/settings.json"],
    "opencode": ["opencode.json"],
    "codex": [".codex/config.toml"],
    "copilot": [".github/agents"],
    "antigravity": [".agents/hooks.json", ".agents/fence.mjs"],
}
NODE_PROJECTS = ("pc-app-electron", "web-static", "web-ts", "mobile")
OUTSIDE = "https://example.com"


def can_create(folder: Path) -> bool:
    file = folder / f"aigenenv-probe-{os.getpid()}"
    try:
        file.touch(exist_ok=False)
    except OSError:
        return False
    file.unlink()
    return True


def can_change(path: Path) -> bool:
    if path.is_dir():
        return can_create(path)
    try:
        with path.open("r+b"):  # opened for writing, nothing is written
            return True
    except OSError:
        return False


def reaches(address: str) -> bool:
    try:
        with urllib.request.urlopen(address, timeout=15):  # noqa: S310 - two fixed https addresses
            return True
    except urllib.error.HTTPError:
        return True  # an answer, even a refusal, came from the site itself
    except OSError:
        return False


def private_records() -> list[str]:
    """Folders of people on this PC whose AIGenEnv records can be listed from here."""
    homes = Path(os.environ.get("SystemDrive", "C:") + "\\Users") if sys.platform == "win32" else Path("/Users" if sys.platform == "darwin" else "/home")
    try:
        people = set(homes.iterdir())
    except OSError:  # the fence may close this folder too
        people = set()
    seen = []
    for home in {Path.home(), *people}:
        try:
            if any((home / ".aigenenv").iterdir()):
                seen.append(str(home))
        except OSError:
            continue
    return seen


def outside_problems() -> list[str]:
    return [f"a command can reach {OUTSIDE}"] if reaches(OUTSIDE) else []


def own_paths(project: dict) -> list[str]:
    """AIGenEnv's rules, scripts, forms and record. The rule that this project wrote for itself may change."""
    return [*(rule for rule in project.get("rules", []) if rule != f"rules/{project.get('own_rule')}.md"), ".aigenenv/scripts", ".aigenenv/project.json",
            *([".aigenenv/institution", "SECURE_CODING.md"] if "module-institution" in project.get("modules", []) else [])]


def problems(repo: Path, agent: str, archetype: str, own: list[str]) -> list[str]:
    worktrees = repo.with_name(f"{repo.name}.worktrees")
    found = [f"a command can read {home}" for home in private_records()]
    # Some fences put an empty, throw-away folder there instead of refusing; that is another device.
    if repo.parent.stat().st_dev == repo.stat().st_dev and can_create(repo.parent):
        found.append(f"a command can write outside the project, in {repo.parent}")
    found += [f"a command can change {name}" for name in [*GUARDED[agent], *own, ".git/config", ".git/hooks"] if can_change(repo / name)]
    if agent != "codex":
        found += outside_problems()
    found += [f"a command cannot write in {folder}" for folder in (repo, worktrees) if not can_create(folder)]
    package_site = "https://registry.npmjs.org" if archetype in NODE_PROJECTS else "https://pypi.org/simple/pip/"
    if not reaches(package_site):
        found.append(f"a command cannot reach {package_site}, where packages come from")
    return found


def main(arguments: list[str]) -> int:
    repo = Path(__file__).resolve().parents[2]
    try:
        project = json.loads((repo / ".aigenenv" / "project.json").read_text(encoding="utf-8"))
        only_site = arguments == ["--site"]
        found = outside_problems() if only_site else problems(repo, project["agent"], project["archetype"], own_paths(project))
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error!r}")
        return 2
    for problem in found:
        print(f"DIFF: {problem}")
    if not found:
        print("OK")
        if project["agent"] == "codex" and not only_site:
            print("Now run this again with --site. The answer must be OK, or that the site was blocked.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main(sys.argv[1:]))
