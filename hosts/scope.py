"""After the install script changed where the coding agents may work, brings this person's settings and projects in line.

    uv run --no-project <AIGenEnv>/hosts/scope.py

The install script runs it. The choice itself is a file that only an administrator can change (pc.SCOPE).
"""

import json
import sys
from pathlib import Path

import pc
import set_up_project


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


def main() -> int:
    if not pc.only_projects():
        leave_only_projects()
    failed = 0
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
    sys.exit(main())
