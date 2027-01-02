"""Opens a project where the human chose: in its coding agent's own window, or in VS Code. The desktop icon runs this.

    uv run --no-project <AIGenEnv>/hosts/open_project.py <project folder>

It asks nothing. The choice is made with the project, and set_up_project.py's --place changes it.
"""

import sys
from pathlib import Path

import changed
import new_version
import pc
import start
import window
from set_up_project import load_project


def in_vscode(folder: str) -> bool:
    try:
        project = load_project(Path(folder).resolve())
    except pc.SetupError:
        return False  # start.py says what is wrong
    return project.opens_in == "vscode"


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print(__doc__)
        return 2
    if not in_vscode(arguments[0]):
        return start.main(arguments)  # it tells of a new version itself
    if sys.stdin.isatty():
        new_version.remind()
        changed.ask(load_project(Path(arguments[0]).resolve()))
    return window.main(arguments)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
