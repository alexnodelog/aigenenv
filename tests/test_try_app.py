"""The copy the human tries, made and run as the skill try-it does it."""

import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request

import pytest
from test_check_scripts import commit, git, repo, run, write  # noqa: F401 - repo is a fixture

APP = """
import http.server, os, pathlib, signal, sys
for name in ("SIGINT", "SIGBREAK"):  # as a window app does not end by Ctrl+C
    hasattr(signal, name) and signal.signal(getattr(signal, name), signal.SIG_IGN)
print("home", pathlib.Path.home())
print("secret", os.environ.get("MY_TOKEN"), os.environ.get("DATABASE_URL"))
pathlib.Path.home().joinpath("typed.txt").write_text("made-up")
if len(sys.argv) > 1:
    http.server.HTTPServer(("127.0.0.1", int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()
"""
PYTHON = sys.executable.replace("\\", "/")


@pytest.fixture
def app(repo):  # noqa: F811
    write(repo, "app.py", APP)
    write(repo, "set_up.py", "import pathlib\npathlib.Path('ready').write_text('yes')\n")
    tell(repo, "app.py")
    return repo


def tell(repo, start, web="a window opens", setup="set_up.py"):  # noqa: F811
    text = f'# app\n\n## Run\n\nSetup: `"{PYTHON}" {setup}`\nStart: `"{PYTHON}" {start}`\nOpen: {web}\n\n## Other\n'
    write(repo, ".aigenenv/entry.md", text)
    commit(repo)


def copy_of(repo):  # noqa: F811
    return repo.with_name("app.worktrees") / f"try-{git(repo, 'rev-parse', 'HEAD')[:12]}"


def test_from_start_to_end(app, monkeypatch):
    monkeypatch.setenv("MY_TOKEN", "s1")
    monkeypatch.setenv("DATABASE_URL", "s2")
    code, text = run(app, "try_app.py", "prepare", "HEAD")
    copy = copy_of(app)
    assert code == 0
    assert text.endswith(f"OK {copy}\n")
    assert (copy / "ready").is_file()
    code, text = run(app, "try_app.py", "run", "HEAD")
    assert code == 0
    assert "secret None None" in text
    assert "ENDED: exit code 0" in text
    assert (copy / ".try-it" / "home" / "typed.txt").is_file()
    assert "secret None None" in (copy / ".try-it" / "log.txt").read_text()
    assert run(app, "copy_repo.py", "list") == (0, "OK\n")
    assert run(app, "try_app.py", "remove", "HEAD") == (0, "OK\n")
    assert not copy.exists()
    assert git(app, "status", "--porcelain", "--", ":!.aigenenv/scripts/__pycache__") == ""


def test_a_failing_app_is_told(app):
    tell(app, "-c 'raise SystemExit(3)'")
    run(app, "try_app.py", "prepare", "HEAD")
    code, text = run(app, "try_app.py", "run", "HEAD")
    assert code == 1
    assert "ENDED: exit code 3" in text


def test_a_web_app_answers_and_stops(app):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    tell(app, f"app.py {port}", web=f"`http://127.0.0.1:{port}`")
    assert run(app, "try_app.py", "prepare", "HEAD")[0] == 0
    script = app / ".aigenenv" / "scripts" / "try_app.py"
    human = subprocess.Popen([sys.executable, script, "run", "HEAD"], cwd=app, stdout=subprocess.PIPE, encoding="utf-8",
                             creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    try:
        for _ in range(50):
            try:
                assert urllib.request.urlopen(f"http://127.0.0.1:{port}/app.py", timeout=2).status == 200
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise AssertionError("no answer")
        code, text = run(app, "try_app.py", "run", "HEAD")
        assert code == 2
        assert f"port {port} is already in use" in text
    finally:
        os.kill(human.pid, getattr(signal, "CTRL_BREAK_EVENT", signal.SIGINT))  # Windows sends no Ctrl+C to one program
    assert "STOPPED" in human.communicate(timeout=20)[0]
    with pytest.raises(OSError):
        urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2)


def test_what_must_not_be_tried(app):
    reviewed = git(app, "rev-parse", "HEAD")
    write(app, "state.md", "x")
    commit(app)
    assert run(app, "try_app.py", "prepare", reviewed)[0] == 0
    write(app, "src/app/a.py", "changed\n")
    commit(app)
    run(app, "try_app.py", "remove", reviewed)
    code, text = run(app, "try_app.py", "prepare", reviewed)
    assert (code, "changed since" in text, "src/app/a.py" in text) == (2, True, True)
    write(app, "web/.env.local", "A=1\n")
    write(app, "web/.env.example", "A=\n")
    commit(app)
    assert run(app, "try_app.py", "prepare", "HEAD") == (2, "ERROR: committed, and may hold a secret: web/.env.local\n")


def test_unfilled_run_section_and_failed_setup_leave_no_copy(app):
    tell(app, "app.py", setup="missing.py")
    code, text = run_loud(app, "prepare")
    assert (code, "ERROR: Setup failed" in text, copy_of(app).exists()) == (2, True, False)
    write(app, ".aigenenv/entry.md", "## Run\n\nSetup: not decided\nStart: not decided\nOpen: not decided\n")
    commit(app)
    assert run(app, "try_app.py", "prepare", "HEAD") == (2, "ERROR: not filled in under ## Run of .aigenenv/entry.md: Setup, Start, Open\n")


def run_loud(repo, action):  # noqa: F811
    """The command that fails writes to the error output itself."""
    result = subprocess.run([sys.executable, repo / ".aigenenv/scripts/try_app.py", action, "HEAD"], cwd=repo, capture_output=True, encoding="utf-8", check=False)
    return result.returncode, result.stdout
