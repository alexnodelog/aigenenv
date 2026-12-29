"""Before AIGenEnv is removed: the coding agents get their own settings back, as far as AIGenEnv changed them.

    uv run --no-project <AIGenEnv>/hosts/give_back.py

The uninstall runs it, while Python is still there. Left in place, our settings name programs that are gone: on Windows
Claude Code would then run no command in any folder. In a project they would allow commands that no fence holds any more.
"""

import json
import sys
from pathlib import Path

import pc
import set_up_project
from codex import host as codex
from scope import take_out
from set_up_project import as_text, on_disk, read_json, write_file


def put(file: Path, text: str) -> None:
    if text.strip():
        write_file(file, text)
    else:
        file.unlink()
    print(f"되돌림: {file}")


def without(file: Path, ours: object, before: object) -> None:
    left = take_out(read_json(file), ours, before)
    put(file, as_text(left) if left else "")


def user_settings() -> None:
    for name, ours in read_json(pc.GIVEN).items():
        file = Path(name)
        if file.is_file():
            without(file, ours, read_json(file.with_name(f"{file.name}.before-aigenenv")))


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
    for name, ours in set_up_project.HOSTS[project.agent].files(project).items():
        file = repo / name
        if not file.is_file():
            continue
        if on_disk(file) == as_text(ours):
            put(file, "")
        elif isinstance(ours, dict):
            without(file, ours, {})
        else:
            print(f"직접 고친 곳이 있어 그대로 둠: {file}")


def main() -> int:
    repos = [Path(json.loads(record.read_text(encoding="utf-8"))["repo"]) for record in sorted((pc.PRIVATE / "projects").glob("*/here.json"))]
    projects = [repo for repo in repos if (repo / set_up_project.RECORD).is_file()]
    failed = 0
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
