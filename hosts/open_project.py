"""Opens a project where the human chose: in its coding agent's own window, or in VS Code. The desktop icon runs this.

    uv run --no-project <AIGenEnv>/hosts/open_project.py <project folder>

It first shows the project's settings and lets the human change them (project_screen.py), unless a program runs it.
"""

import sys
from pathlib import Path

import changed
import new_version
import pc
import project_screen
import start
import window
from set_up_project import load_project


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print(__doc__)
        return 2
    repo = Path(arguments[0]).resolve()
    try:
        if sys.stdin.isatty():
            project_screen.ask(repo)
        project = load_project(repo)
    except pc.SetupError:
        return start.main(arguments)  # it says what is wrong
    except EOFError:  # nobody is there; Windows calls the empty input NUL a terminal too
        project = load_project(repo)
    except KeyboardInterrupt:
        return 1
    if project.opens_in != "vscode":
        return start.main(arguments)  # it tells of a new version itself
    if sys.stdin.isatty():
        new_version.remind()
        changed.ask(project)
    return window.main(arguments)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
