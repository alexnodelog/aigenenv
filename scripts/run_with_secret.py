# /// script
# requires-python = ">=3.12"
# ///
"""Asks for one secret without showing it, and runs a command that finds it in its environment.

    uv run .aigenenv/scripts/run_with_secret.py DATABASE_URL uv run python -m app.adapters.migrate

For the human, in their own terminal, the same line in every shell. The secret is written to no file and no
command history. The exit code is the command's.
"""

import getpass
import os
import re
import shutil
import subprocess
import sys


def ask(name: str) -> str:
    """The value already in the environment, or what the human types."""
    value = os.environ.get(name) or getpass.getpass(f"{name} (what you paste is not shown): ")
    return value.strip().strip("'\"")


def program(name: str) -> str:
    """The whole path: Windows starts pnpm.cmd only by that."""
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError(f"not found on this PC: {name}")
    return found


def main(arguments: list[str]) -> int:
    if len(arguments) < 2 or not re.fullmatch(r"[A-Z][A-Z0-9_]*", arguments[0]):
        print("ERROR: give the name of the variable, then the command")
        return 2
    name, command = arguments[0], arguments[1:]
    try:
        value = ask(name)
        if not value:
            print(f"ERROR: {name} is empty")
            return 2
        return subprocess.run([program(command[0]), *command[1:]], env={**os.environ, name: value}, check=False).returncode
    except OSError as error:
        print(f"ERROR: {error}")
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main(sys.argv[1:]))
