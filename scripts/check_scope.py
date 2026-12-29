# /// script
# requires-python = ">=3.12"
# ///
"""Says whether everything changed since a commit is inside the task's file scope.

    uv run .aigenenv/scripts/check_scope.py --base <BASE> --scope src/app/report.py tests/ --delete src/app/old.py

Committed, staged, unstaged and new files all count. A folder in the scope covers every file under it.
A change of more than 400 lines, lockfiles aside, is reported but does not fail.
"""

import argparse
import subprocess
import sys
from pathlib import Path

LARGE = 400
LOCKFILES = ("uv.lock", "pnpm-lock.yaml")


class CheckError(Exception):
    """The check could not be made."""


def git(*arguments: str) -> str:
    result = subprocess.run(["git", *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    if result.returncode != 0:
        raise CheckError(result.stderr.strip() or f"git {arguments[0]} failed")
    return result.stdout


def clean(path: str) -> str:
    path = path.replace("\\", "/").removeprefix("./").rstrip("/")
    if not path or path == "." or path.startswith("/") or ":" in path or ".." in path.split("/"):
        raise CheckError(f"not a path inside the repository: {path or '(empty)'}")
    return path


def covers(scope: list[str], path: str) -> bool:
    return any(path == entry or path.startswith(f"{entry}/") for entry in scope)


def new_files() -> list[str]:
    """Files git does not follow yet and does not ignore."""
    return [path for path in git("ls-files", "--others", "--exclude-standard", "-z").split("\0") if path]


def changes(base: str) -> dict[str, str]:
    """Path → A, M, D or T. A rename is a deletion and a new file."""
    fields = git("diff", "--no-renames", "--name-status", "-z", base).split("\0")
    found = dict(zip(fields[1::2], fields[0::2], strict=False))
    return found | dict.fromkeys(new_files(), "A")


def links(base: str) -> list[str]:
    """Symbolic links added or changed: one can point outside the scope."""
    rows = git("diff", "--no-renames", "--raw", "-z", base).split("\0")
    return [path for row, path in zip(rows[0::2], rows[1::2], strict=False) if row.split()[1] == "120000"]


def changed_lines(base: str) -> int:
    total = 0
    for row in git("diff", "--no-renames", "--numstat", "-z", base).split("\0"):
        if row:
            added, removed, path = row.split("\t", 2)
            if added != "-" and path.rsplit("/", 1)[-1] not in LOCKFILES:
                total += int(added) + int(removed)
    for path in new_files():
        file = Path(path)
        if file.name not in LOCKFILES and file.is_file() and not file.is_symlink():
            data = file.read_bytes()
            if b"\0" not in data:  # git counts no lines in a binary file either
                total += len(data.splitlines())
    return total


def check(base: str, scope: list[str], delete: list[str]) -> list[str]:
    problems = []
    for path, kind in sorted(changes(base).items()):
        if kind == "D":
            if path not in delete:
                problems.append(f"{path} deleted, not listed under files to delete")
        elif not covers(scope, path):
            problems.append(f"{path} outside the file scope")
    return problems + [f"{path} is a symbolic link" for path in links(base)]


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True)
    parser.add_argument("--scope", nargs="+", required=True)
    parser.add_argument("--delete", nargs="*", default=[])
    chosen = parser.parse_args(arguments)
    try:
        # From the top folder, where git's paths and the plan's paths mean the same.
        if git("rev-parse", "--show-prefix").strip():
            raise CheckError("run this at the top of the repository")
        git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{chosen.base}^{{commit}}")
        problems = check(chosen.base, [clean(path) for path in chosen.scope], [clean(path) for path in chosen.delete])
        lines = changed_lines(chosen.base)
    except CheckError as error:
        print(f"ERROR: {error}")
        return 2
    for problem in problems:
        print(f"DIFF: {problem}")
    if lines > LARGE:
        print(f"LARGE: {lines} changed lines, more than {LARGE}. Is all of it what the task asks for?")
    if not problems:
        print("OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main(sys.argv[1:]))
