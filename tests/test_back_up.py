"""Backup and restore with stand-ins for age and the PostgreSQL programs, which GitHub's machines do not all have."""

import os
import sys
from pathlib import Path

import pytest
from test_check_scripts import repo, run  # noqa: F401 - repo is a fixture

URL = "postgresql://someone:pw@db.example.invalid/app"
STAND_INS = {
    "pg_dump": """
if "--version" in args: print("pg_dump (PostgreSQL) 18.1"); sys.exit()
out.write(bytes(range(256)) * 2000); out.flush(); sys.exit(int(os.environ.get("DUMP", "0")))""",
    "age": """
data = Path(args[-1]).read_bytes() if "--decrypt" in args else sys.stdin.buffer.read()
data = data[::-1]
if "--decrypt" in args: out.write(data)
else: Path(args[args.index("-o") + 1]).write_bytes(data)""",
    "pg_restore": """
Path(os.environ["STORE"]).write_bytes(sys.stdin.buffer.read())""",
    "psql": """
if "server_version_num" in " ".join(args): print("180003")
else: print(3 if Path(os.environ["STORE"]).exists() else 0)""",
}


@pytest.fixture
def pc(repo, tmp_path, monkeypatch):  # noqa: F811
    folder = tmp_path / "programs"
    folder.mkdir()
    for name, body in STAND_INS.items():
        (folder / f"{name}.py").write_text(f"import os, sys\nfrom pathlib import Path\nargs, out = sys.argv[1:], sys.stdout.buffer\n{body}\n")
        if sys.platform == "win32":
            (folder / f"{name}.bat").write_text(f'@"{sys.executable}" "{folder / name}.py" %*\n')
        else:
            (folder / name).write_text(f'#!/bin/sh\nexec "{sys.executable}" "{folder / name}.py" "$@"\n')
            (folder / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("STORE", str(tmp_path / "store"))
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("RESTORE_URL", URL)
    (repo / "backup-key.pub").write_text("age1pq1x")
    return repo


def test_a_backup_comes_back_byte_for_byte(pc, tmp_path):
    assert run(pc, "back_up.py", "check") == (0, "OK\n")
    assert run(pc, "back_up.py", "dump", "a.dump.age", "--key", "backup-key.pub") == (0, "OK\n")
    assert run(pc, "back_up.py", "restore", "a.dump.age", "--key", "backup-key.pub") == (0, "OK\n")
    assert (tmp_path / "store").read_bytes() == bytes(range(256)) * 2000


def test_a_failed_dump_leaves_no_file(pc, monkeypatch):
    monkeypatch.setenv("DUMP", "1")
    assert run(pc, "back_up.py", "dump", "a.dump.age", "--key", "backup-key.pub") == (2, "ERROR: pg_dump failed\n")
    assert not list(Path(pc).glob("a.dump.age*"))


def test_nothing_is_overwritten(pc, tmp_path):
    (pc / "a.dump.age").write_text("old")
    code, text = run(pc, "back_up.py", "dump", "a.dump.age", "--key", "backup-key.pub")
    assert (code, "already there" in text, (pc / "a.dump.age").read_text()) == (2, True, "old")
    (tmp_path / "store").write_text("data of the live app")
    code, text = run(pc, "back_up.py", "restore", "a.dump.age", "--key", "backup-key.pub")
    assert (code, "not empty: 3 tables" in text) == (2, True)
    assert (tmp_path / "store").read_text() == "data of the live app"


def test_a_secret_reaches_only_the_command(pc):
    show = "import os; print(os.environ['DATABASE_URL'])"
    assert run(pc, "run_with_secret.py", "DATABASE_URL", sys.executable, "-c", show) == (0, f"{URL}\n")
    assert run(pc, "run_with_secret.py", "DATABASE_URL", sys.executable, "-c", "raise SystemExit(4)")[0] == 4
    assert run(pc, "run_with_secret.py", "DATABASE_URL")[0] == 2
    assert run(pc, "run_with_secret.py", "DATABASE_URL", "no-such-program")[0] == 2
