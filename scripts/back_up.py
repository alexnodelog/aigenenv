# /// script
# requires-python = ">=3.12"
# ///
"""Backs up a PostgreSQL database into an encrypted file, and restores one into an empty database.

    uv run .aigenenv/scripts/back_up.py check
    uv run .aigenenv/scripts/back_up.py dump <new file>.dump.age --key backup-key.pub
    uv run .aigenenv/scripts/back_up.py restore <file>.dump.age --key <path of backup-key.txt>

For the human, in their own terminal, the same line in every shell. It asks for the database's direct URL without
showing it: DATABASE_URL for check and dump, RESTORE_URL for restore. No unencrypted file is written.
"check" compares the versions: a dump by a newer pg_dump may not restore into the older server.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

from run_with_secret import ask, program

# Everything but the system's own and what Neon and others install for themselves.
TABLES = "select count(*) from pg_tables where schemaname not in ('pg_catalog', 'information_schema') and schemaname not like 'pg_toast%'"


class CheckError(Exception):
    """The work could not be done."""


def output(command: list[str]) -> str:
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if result.returncode != 0:
        raise CheckError(result.stderr.strip() or f"{Path(command[0]).stem} failed")
    return result.stdout.strip()


def query(url: str, sql: str) -> str:
    return output([program("psql"), "--no-psqlrc", "--no-password", "--tuples-only", "--no-align", "--command", sql, "--dbname", url])


def chain(first: list[str], second: list[str]) -> None:
    """first | second, where a failure of either one counts. A shell's own pipe hides the first one's, and
    Windows PowerShell's changes the bytes."""
    with subprocess.Popen(first, stdout=subprocess.PIPE) as source:
        with subprocess.Popen(second, stdin=source.stdout) as target:
            source.stdout.close()  # so that the first one ends when the second one does
    failed = [Path(command[0]).stem for command, done in ((first, source), (second, target)) if done.returncode != 0]
    if failed:
        raise CheckError(f"{' and '.join(failed)} failed")


def versions() -> tuple[int, int]:
    client = int(re.search(r"\d+", output([program("pg_dump"), "--version"]))[0])
    return client, int(query(ask("DATABASE_URL"), "show server_version_num")) // 10000


def dump(file: Path, key: Path) -> None:
    if file.exists():
        raise CheckError(f"already there: {file}")
    if not key.is_file():
        raise CheckError(f"no public key file: {key}")
    commands = [program("pg_dump"), "--format=custom", "--no-owner", "--no-password", "--dbname"], [program("age"), "--encrypt", "-R", str(key), "-o"]
    part = file.with_name(f"{file.name}.part")
    try:
        chain([*commands[0], ask("DATABASE_URL")], [*commands[1], str(part)])
        part.rename(file)
    finally:
        part.unlink(missing_ok=True)


def restore(file: Path, key: Path) -> None:
    for wanted in (file, key):
        if not wanted.is_file():
            raise CheckError(f"no such file: {wanted}")
    url = ask("RESTORE_URL")
    if (tables := query(url, TABLES)) != "0":
        raise CheckError(f"that database is not empty: {tables} tables. Nothing was changed")
    chain([program("age"), "--decrypt", "-i", str(key), str(file)],
          [program("pg_restore"), "--no-owner", "--no-acl", "--exit-on-error", "--no-password", "--dbname", url])
    if query(url, TABLES) == "0":
        raise CheckError("the backup holds no table")


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("check")
    for action in ("dump", "restore"):
        actions.add_parser(action).add_argument("file", type=Path)
        actions.choices[action].add_argument("--key", type=lambda text: Path(text).expanduser(), required=True)
    asked = parser.parse_args(arguments)
    try:
        if asked.action == "check":
            client, server = versions()
            if client != server:
                print(f"DIFF: pg_dump is version {client}, the server {server}")
                return 1
        elif asked.action == "dump":
            dump(asked.file, asked.key)
        else:
            restore(asked.file, asked.key)
    except (CheckError, OSError) as error:
        print(f"ERROR: {error}")
        return 2
    print("OK")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main(sys.argv[1:]))
