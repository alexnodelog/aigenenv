# /// script
# requires-python = ">=3.12"
# ///
"""Lets the human try the app: a copy of one commit, with home folders of its own, started in the human's terminal.

    uv run .aigenenv/scripts/try_app.py prepare <commit>     the coding agent: makes the copy and runs Setup in it
    uv run .aigenenv/scripts/try_app.py run <commit>         the human: starts the app; Ctrl+C stops it
    uv run .aigenenv/scripts/try_app.py remove <commit>      deletes the copy and what was typed into it

The human starts the app because the fence stands between them and an app started inside it: on Linux no browser
outside reaches it, and it ends with the command that started it. Setup, which downloads and runs other people's
code, stays inside.
Setup, Start and Open are read from "## Run" of .aigenenv/entry.md at that commit. What the app prints is also in
.try-it/log.txt of the copy.
"""

import argparse
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.parse
from pathlib import Path
from typing import IO

from copy_repo import COPIES, REPO, CheckError, commit_id, delete, git, path_of

WINDOWS = sys.platform == "win32"
RECORDS = ("state.md", "known-issues.md")  # what may change after the review
SECRET = re.compile(r"TOKEN|SECRET|PASSWORD|KEY|CREDENTIAL|_URL$|_DSN$", re.IGNORECASE)


def full(commit: str) -> str:
    found = commit_id(REPO, commit)
    if not found:
        raise CheckError(f"no such commit: {commit}")
    return found


def place(commit: str) -> Path:
    return path_of(f"try-{commit[:12]}")


def existing(commit: str) -> Path:
    path = place(commit)
    if not (path / ".try-it").is_dir():
        raise CheckError(f"no copy to try: {path}")
    return path


def run_section(commit: str) -> dict[str, str]:
    text = git(REPO, "show", f"{commit}:.aigenenv/entry.md")
    section = re.search(r"^## Run\n(.*?)(?=^## |\Z)", f"{text}\n", re.MULTILINE | re.DOTALL)
    lines = dict(re.findall(r"^(Setup|Start|Open): *(.+?) *$", section[1] if section else "", re.MULTILINE))
    missing = [name for name in ("Setup", "Start", "Open") if lines.get(name, "not decided") == "not decided"]
    if missing:
        raise CheckError(f"not filled in under ## Run of .aigenenv/entry.md: {', '.join(missing)}")
    return lines


def commands(line: str) -> list[list[str]]:
    """`one` · `two`, or one command with no marks around it."""
    parts = re.findall(r"`([^`]+)`", line) or [line]
    return [] if parts in (["none"], ["None"]) else [shlex.split(part) for part in parts]


def program(command: list[str]) -> list[str]:
    found = shutil.which(command[0])
    if not found:
        raise CheckError(f"not found on this PC: {command[0]}")
    return [found, *command[1:]]


def environment(path: Path) -> dict[str, str]:
    """The app's own home folders, and the package managers' files where Setup put them."""
    home = path / ".try-it" / "home"
    cache = REPO / ".aigenenv" / "cache"
    given = {name: value for name, value in os.environ.items() if not SECRET.search(name) and name != "VIRTUAL_ENV"}
    display = Path.home() / ".Xauthority"
    if "XAUTHORITY" not in given and display.is_file():  # Linux: without it no window opens
        given["XAUTHORITY"] = str(display)
    places = {
        "HOME": home, "USERPROFILE": home, "APPDATA": home / "AppData" / "Roaming", "LOCALAPPDATA": home / "AppData" / "Local",
        "XDG_CONFIG_HOME": home / ".config", "XDG_DATA_HOME": home / ".local" / "share",
        "XDG_STATE_HOME": home / ".local" / "state", "XDG_CACHE_HOME": home / ".cache",
        "UV_CACHE_DIR": cache / "uv", "PNPM_HOME": cache / "pnpm-home", "pnpm_config_store_dir": cache / "pnpm-store",
    }
    android = Path.home() / ".android"
    if android.is_dir():  # the phone emulator, and what Android's build tool has already downloaded
        places |= {"ANDROID_USER_HOME": android, "ANDROID_AVD_HOME": android / "avd", "GRADLE_USER_HOME": Path.home() / ".gradle"}
        places |= {name: Path(os.environ[name]) for name in places if name.startswith(("ANDROID", "GRADLE")) and name in os.environ}
    for folder in places.values():
        folder.mkdir(parents=True, exist_ok=True)
    return given | {name: str(folder) for name, folder in places.items()}


def prepare(commit: str) -> None:
    head = commit_id(REPO, "HEAD")
    changed = [name for name in git(REPO, "diff", "--name-only", commit, head).splitlines() if name not in RECORDS]
    if changed:
        raise CheckError(f"changed since {commit[:12]}: {', '.join(changed[:5])}")
    names = git(REPO, "ls-tree", "-r", "-z", "--name-only", commit).split("\0")
    secret = [name for name in names if re.fullmatch(r"\.env(\..+)?", name.rsplit("/", 1)[-1]) and not name.endswith(".env.example")]
    if secret:
        raise CheckError(f"committed, and may hold a secret: {', '.join(secret)}")
    lines, path = run_section(commit), place(commit)
    if path.exists():
        raise CheckError(f"already there: {path}")
    COPIES.mkdir(exist_ok=True)
    parcel = path.with_name(f"{path.name}.tar")
    try:
        git(REPO, "archive", "--format=tar", "-o", str(parcel), commit)
        (path / ".try-it").mkdir(parents=True)
        with tarfile.open(parcel) as files:
            files.extractall(path, filter="data")  # refuses a link that leads out of the copy
        for command in commands(lines["Setup"]):
            print(f"Setup: {shlex.join(command)}", flush=True)
            done = subprocess.run(program(command), cwd=path, env=environment(path), stdin=subprocess.DEVNULL, check=False)
            if done.returncode != 0:
                raise CheckError(f"Setup failed: {shlex.join(command)}")
    except (CheckError, OSError, tarfile.TarError):
        if path.exists():
            delete(path)
        raise
    finally:
        parcel.unlink(missing_ok=True)
    print(f"Start: {lines['Start']}", f"Open: {lines['Open']}", f"OK {path}", sep="\n")


def confirm_free(open_line: str) -> None:
    found = re.search(r"https?://[^\s`]+", open_line)
    address = urllib.parse.urlsplit(found[0]) if found else None
    if not address or not address.port:
        return
    try:
        socket.create_connection((address.hostname, address.port), timeout=2).close()
    except OSError:
        return
    raise CheckError(f"port {address.port} is already in use on this PC. Close the other program first")


def stop(app: subprocess.Popen) -> None:
    """The app and everything it started."""
    if WINDOWS:
        if app.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(app.pid)], capture_output=True, check=False)
        return
    for number in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(app.pid, number)
            app.wait(10)
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            continue


def show(printed: IO[bytes], log_file: Path) -> None:
    with log_file.open("ab") as log:
        for line in printed:
            log.write(line)
            log.flush()
            print(line.decode("utf-8", errors="replace"), end="", flush=True)


def run(commit: str) -> int:
    path, lines = existing(commit), run_section(commit)
    confirm_free(lines["Open"])
    start = commands(lines["Start"])
    if len(start) != 1:
        raise CheckError("Start in ## Run has to be one command")
    # uv and pnpm download nothing out here: Setup did that inside the fence. Android's build tool may.
    fixed = {"UV_NO_SYNC": "1", "UV_OFFLINE": "1", "pnpm_config_verify_deps_before_run": "false", "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}
    print(f"Start: {shlex.join(start[0])}", f"Open: {lines['Open']}", "Ctrl+C: stop", "", sep="\n", flush=True)
    app = subprocess.Popen(program(start[0]), cwd=path, env=environment(path) | fixed, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=not WINDOWS)
    for name in ("SIGHUP", "SIGTERM", "SIGBREAK"):  # the terminal window was closed; SIGBREAK is Windows' name for it
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.default_int_handler)
    # Read beside the wait: on Windows Ctrl+C does not interrupt a read, and a window app need not end by it.
    reader = threading.Thread(target=show, args=(app.stdout, path / ".try-it" / "log.txt"), daemon=True)
    reader.start()
    try:
        while app.poll() is None:
            time.sleep(0.2)
        code = app.returncode
        reader.join(5)
        print(f"ENDED: exit code {code}")
    except KeyboardInterrupt:
        code = 0
        print("\nSTOPPED")
    finally:
        stop(app)
    return 1 if code else 0


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("prepare", "run", "remove"))
    parser.add_argument("commit")
    asked = parser.parse_args(arguments)
    try:
        if REPO.parent.name.endswith(".worktrees"):
            raise CheckError("run this in the repository, not in a copy")
        commit = full(asked.commit)
        if asked.action == "run":
            return run(commit)
        if asked.action == "prepare":
            prepare(commit)
        else:
            delete(existing(commit))
            print("OK")
    except (CheckError, OSError, tarfile.TarError) as error:
        print(f"ERROR: {error}")
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main(sys.argv[1:]))
