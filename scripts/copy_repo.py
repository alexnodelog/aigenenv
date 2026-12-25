# /// script
# requires-python = ">=3.12"
# ///
"""Makes, brings back and removes the copies of the repository that builders and reviewers work in.

    uv run .aigenenv/scripts/copy_repo.py make <task id> --at <commit> --task
    uv run .aigenenv/scripts/copy_repo.py make review-<task id>-<short SHA> --at <commit>
    uv run .aigenenv/scripts/copy_repo.py list
    uv run .aigenenv/scripts/copy_repo.py bring <task id> --base <commit>
    uv run .aigenenv/scripts/copy_repo.py remove <name>

A copy is a whole repository of its own, in ../<repository>.worktrees/<name>, so a commit made there writes
nothing in this one. "make --task" starts the branch task/<task id>; without it the copy has no branch.
"bring" takes the commits of that branch into this repository; it only ever adds commits to a branch.
"list" prints one line for each copy: name, branch, commit, clean or dirty.
The fence keeps commands from changing this repository's git settings and hooks, but not a copy's, so every
use of a copy first compares them with this repository's.
"""

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COPIES = REPO.with_name(f"{REPO.name}.worktrees")
# On Windows the fence is another account, so git would refuse either side the other one's folders.
GIT = ("git", "-c", "safe.directory=*", "-C")
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
# "git init" writes these by looking at the disk; they are true or false (or 0) and run nothing.
SET_BY_GIT = {
    "core.repositoryformatversion", "core.filemode", "core.bare", "core.logallrefupdates", "core.symlinks",
    "core.ignorecase", "core.precomposeunicode",
}
# About this repository's own folder and its remotes: a copy has neither.
NOT_COPIED = ("remote.", "branch.", "extensions.", "core.worktree")


class CheckError(Exception):
    """The work could not be done; nothing was lost."""


class Difference(Exception):
    """The copy is not in the state it has to be in."""


def git(folder: Path, *arguments: str, check: bool = True) -> str:
    result = subprocess.run([*GIT, str(folder), *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    if check and result.returncode != 0:
        raise CheckError(result.stderr.strip() or f"git {arguments[0]} failed")
    return result.stdout.strip() if result.returncode == 0 else ""


def succeeds(folder: Path, *arguments: str) -> bool:
    return subprocess.run([*GIT, str(folder), *arguments], capture_output=True, check=False).returncode == 0


def commit_id(folder: Path, name: str) -> str:
    return git(folder, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{name}^{{commit}}", check=False)


def path_of(name: str) -> Path:
    if not NAME.fullmatch(name):
        raise CheckError(f"not a name for a copy: {name}")
    path = COPIES / name
    if COPIES.is_symlink() or path.is_symlink():
        raise CheckError(f"a link, not a folder: {path}")
    return path


def settings(folder: Path) -> list[tuple[str, str]]:
    """Read as a plain file: git itself would already act on some of them."""
    text = git(folder, "config", "--file", str(folder / ".git" / "config"), "--no-includes", "--list", "-z")
    pairs = (entry.partition("\n") for entry in text.split("\0") if entry)
    return [(key, value) for key, _, value in pairs]


def copied_settings() -> list[tuple[str, str]]:
    return [(key, value) for key, value in settings(REPO) if key not in SET_BY_GIT and not key.startswith(NOT_COPIED)]


def hooks(folder: Path) -> dict[str, bytes]:
    found = (folder / ".git" / "hooks").glob("*")
    return {file.name: file.read_bytes() for file in found if file.is_file() and file.suffix != ".sample"}


def confirm_settings(path: Path) -> None:
    """Before git runs in the copy: a changed setting or hook can start any program."""
    own = path / ".git"
    if own.is_symlink() or not own.is_dir():
        raise CheckError(f"not a copy of the repository: {path}")
    if (own / "config").is_symlink() or (own / "hooks").is_symlink():
        raise Difference(f"{path.name}: git settings or hooks are a link")
    strange = [name for name in ("commondir", "config.worktree", "objects/info/alternates") if (own / name).exists()]
    if strange:
        raise Difference(f"{path.name}: unexpected in .git: {', '.join(strange)}")
    found = settings(path)
    rest = [(key, value) for key, value in found if not (key in SET_BY_GIT and value in ("true", "false", "0"))]
    wanted = copied_settings()
    if rest != wanted:
        keys = sorted({key for key, _ in set(rest) ^ set(wanted)}) or ["the order"]
        raise Difference(f"{path.name}: git settings differ from the repository's: {', '.join(keys)}")
    if hooks(path) != hooks(REPO):
        raise Difference(f"{path.name}: git hooks differ from the repository's")


def delete(path: Path) -> None:
    def writable(function, name, _error):
        os.chmod(name, stat.S_IWRITE)  # git's object files are read-only, and Windows does not delete those
        function(name)

    shutil.rmtree(path, onexc=writable)


def carry(source: Path, target: Path, name: str, what: list[str], refs: list[str]) -> None:
    """Commits go through a file: a fetch from a folder fails when another Windows account owns it."""
    parcel = COPIES / f"{name}.{os.getpid()}.bundle"
    try:
        git(source, "bundle", "create", "--quiet", str(parcel), *what)
        git(target, "-c", "fetch.fsckObjects=true", "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", str(parcel), *refs)
    finally:
        parcel.unlink(missing_ok=True)


def make(name: str, at: str, task: bool) -> str:
    path, commit, branch = path_of(name), commit_id(REPO, at), f"task/{name}"
    if not commit:
        raise CheckError(f"no such commit: {at}")
    if path.exists():
        raise CheckError(f"already there: {path}")
    if task and commit_id(REPO, f"refs/heads/{branch}"):
        raise CheckError(f"the branch {branch} already exists")
    if not git(REPO, "for-each-ref", "--count=1", "--contains", commit, "refs/heads") and commit != commit_id(REPO, "HEAD"):
        raise CheckError(f"on no branch: {commit}")
    COPIES.mkdir(exist_ok=True)
    try:
        git(REPO, "init", "--quiet", "--template=", "--initial-branch=unused", str(path))
        for key, value in copied_settings():
            git(path, "config", "--local", "--add", key, value)
        (path / ".git" / "hooks").mkdir(exist_ok=True)
        for file in hooks(REPO):
            shutil.copy2(REPO / ".git" / "hooks" / file, path / ".git" / "hooks" / file)
        carry(REPO, path, name, ["HEAD", "--branches", "--tags"], ["+refs/heads/*:refs/remotes/original/*", "+refs/tags/*:refs/tags/*", "+HEAD:refs/remotes/original/HEAD"])
        git(path, "switch", "--quiet", *(["--no-track", "--create", branch] if task else ["--detach"]), commit)
        confirm_settings(path)
        if task:
            git(REPO, "branch", "--no-track", branch, commit)
    except (CheckError, Difference, OSError):
        if path.exists():
            delete(path)
        raise
    return str(path)


def bring(name: str, base: str) -> str:
    path, branch = path_of(name), f"task/{name}"
    confirm_settings(path)
    on = git(path, "symbolic-ref", "--short", "--quiet", "HEAD", check=False)
    if on != branch:
        raise Difference(f"{name}: on {on or 'no branch'}, not on {branch}")
    head, here, start = commit_id(path, "HEAD"), commit_id(REPO, f"refs/heads/{branch}"), commit_id(REPO, base)
    if not start or not here:
        raise CheckError(f"not in this repository: {base if not start else branch}")
    for commit, what in ((start, "the base commit"), (here, f"the last commit of {branch} here")):
        if not succeeds(path, "merge-base", "--is-ancestor", commit, head):
            raise Difference(f"{name}: {what} is no longer in its history")
    if head != here:
        carry(path, REPO, name, [f"refs/heads/{branch}", f"^{here}"], [f"refs/heads/{branch}:refs/heads/{branch}"])
        if commit_id(REPO, f"refs/heads/{branch}") != head:
            raise CheckError(f"{branch} did not arrive")
    return head


def remove(name: str) -> str:
    path = path_of(name)
    confirm_settings(path)
    if git(path, "status", "--porcelain"):
        raise Difference(f"{name}: uncommitted changes")
    refs = git(path, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/stash").split()
    for ref in ["HEAD", *refs]:
        commit = commit_id(path, ref)
        kept = commit_id(REPO, commit) and (
            git(REPO, "for-each-ref", "--count=1", "--contains", commit) or succeeds(REPO, "merge-base", "--is-ancestor", commit, "HEAD")
        )
        if not kept:
            raise Difference(f"{name}: {ref} has commits that are only in the copy")
    delete(path)
    return name


def show() -> list[str]:
    lines = []
    for path in sorted(COPIES.iterdir()) if COPIES.is_dir() else []:
        if not (path / ".git").exists():  # a try-it copy, or the fence's own temporary folder
            continue
        confirm_settings(path_of(path.name))
        branch = git(path, "symbolic-ref", "--short", "--quiet", "HEAD", check=False) or "(no branch)"
        state = "dirty" if git(path, "status", "--porcelain") else "clean"
        lines.append(f"{path.name} {branch} {commit_id(path, 'HEAD')} {state}")
    return lines


def parse(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list")
    for action in ("make", "bring", "remove"):
        actions.add_parser(action).add_argument("name")
    actions.choices["make"].add_argument("--at", required=True)
    actions.choices["make"].add_argument("--task", action="store_true")
    actions.choices["bring"].add_argument("--base", required=True)
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    asked = parse(arguments)
    try:
        if REPO.parent.name.endswith(".worktrees"):
            raise CheckError("run this in the repository, not in a copy")
        if asked.action == "list":
            print(*show(), "OK", sep="\n")
        elif asked.action == "make":
            print("OK", make(asked.name, asked.at, asked.task))
        elif asked.action == "bring":
            print("OK", bring(asked.name, asked.base))
        else:
            print("OK", remove(asked.name))
    except Difference as difference:
        print(f"DIFF: {difference}")
        return 1
    except (CheckError, OSError) as error:
        print(f"ERROR: {error}")
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main(sys.argv[1:]))
