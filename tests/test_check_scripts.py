"""Runs the check scripts as a project does: copied into it, by their command line."""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "app"
    (folder / ".aigenenv").mkdir(parents=True)
    shutil.copytree(SCRIPTS, folder / ".aigenenv" / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    git(folder, "init", "-q")
    write(folder, "src/app/a.py", "a = 1\n")
    write(folder, "src/app/old.py", "old = 1\n")
    commit(folder)
    return folder


def git(repo, *arguments):
    author = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false"]
    return subprocess.run(["git", "-C", repo, *author, *arguments], capture_output=True, encoding="utf-8", check=True).stdout.strip()


def commit(repo):
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "x")


def write(repo, name, text):
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text, encoding="utf-8")


def run(repo, name, *arguments):
    result = subprocess.run([sys.executable, repo / ".aigenenv" / "scripts" / name, *arguments], cwd=repo, capture_output=True, encoding="utf-8", check=False)
    assert not result.stderr
    return result.returncode, result.stdout


def scope(repo, *arguments):
    return run(repo, "check_scope.py", "--base", git(repo, "rev-parse", "HEAD"), *arguments)


def test_changes_inside_the_scope_pass(repo):
    write(repo, "src/app/a.py", "a = 2\n")
    write(repo, "tests/test_a.py", "x\n")
    (repo / "src/app/old.py").unlink()
    assert scope(repo, "--scope", "src/app/a.py", "tests/", "--delete", "src/app/old.py") == (0, "OK\n")


def test_everything_outside_the_scope_is_named(repo):
    base = git(repo, "rev-parse", "HEAD")
    write(repo, "src/app/a.py", "a = 2\n")
    commit(repo)
    write(repo, "src/application.py", "new, and only its name starts like the scope\n")
    write(repo, "한글.txt", "x\n")
    (repo / "src/app/old.py").unlink()
    code, text = run(repo, "check_scope.py", "--base", base, "--scope", "src/app/b.py", "src/app/old.py", "src/appli")
    assert code == 1
    assert [line.split()[1] for line in text.splitlines()] == ["src/app/a.py", "src/app/old.py", "src/application.py", "한글.txt"]


def test_moving_a_file_out_of_the_scope_is_found(repo):
    git(repo, "mv", "src/app/a.py", "src/a.py")
    code, text = scope(repo, "--scope", "src/app")
    assert code == 1
    assert "src/a.py outside" in text
    assert "src/app/a.py deleted" in text


def test_a_large_change_is_reported_but_passes(repo):
    write(repo, "src/app/a.py", "a = 1\n" * 500)
    write(repo, "uv.lock", "x\n" * 5000)
    code, text = scope(repo, "--scope", "src/app/a.py", "uv.lock")
    assert code == 0
    assert "LARGE: 499 " in text


def test_new_files_count_before_they_are_added(repo):
    write(repo, "src/app/new.py", "a = 1\n" * 500)
    write(repo, "pnpm-lock.yaml", "x\n" * 5000)
    (repo / "src/app/icon.png").write_bytes(b"\0\n" * 900)
    before = scope(repo, "--scope", "src/app", "pnpm-lock.yaml")
    assert "LARGE: 500 " in before[1]
    git(repo, "add", "-A")
    assert scope(repo, "--scope", "src/app", "pnpm-lock.yaml") == before


# These import the app's own models, so they need its .venv. A released app has uv.lock already.
READS_THE_APP = ("institution_docs.py", "institution_move.py", "institution_values.py")


@pytest.mark.parametrize("name", [file.name for file in sorted(SCRIPTS.glob("*.py")) if file.name not in READS_THE_APP])
def test_a_script_leaves_nothing_in_a_python_project(repo, name):
    write(repo, "pyproject.toml", '[project]\nname = "app"\nversion = "0.1.0"\nrequires-python = ">=3.12"\n')
    commit(repo)
    # What it answers does not matter here; uv would write uv.lock and .venv before the script starts.
    subprocess.run(["uv", "run", f".aigenenv/scripts/{name}"], cwd=repo, capture_output=True, check=False)
    left = [path for path in git(repo, "status", "--porcelain", "--ignored").splitlines() if "__pycache__" not in path]
    assert left == []


@pytest.mark.skipif(sys.platform == "win32", reason="needs a right most Windows accounts do not have")
def test_a_new_symbolic_link_fails(repo):
    (repo / "src/app/link").symlink_to("/etc")
    git(repo, "add", "-A")
    assert scope(repo, "--scope", "src/app") == (1, "DIFF: src/app/link is a symbolic link\n")


@pytest.mark.parametrize("path", ["..", "/etc", "C:\\x", "."])
def test_a_scope_outside_the_repository_is_an_error(repo, path):
    assert scope(repo, "--scope", path)[0] == 2


def test_an_unknown_base_is_an_error(repo):
    assert run(repo, "check_scope.py", "--base", "nothing", "--scope", "src")[0] == 2


# Made up: a valid check digit, or a birth date with a hyphen.
RESIDENT = "900101-1234568"
CARD = "4111 1111 1111 1111"


@pytest.mark.parametrize(("text", "kind"), [
    (RESIDENT, "resident"), ("9001011234568", "resident"), ("210305-3999999", "resident"),
    (CARD, "card"), ("4111111111111111", "card"), ("010-1234-5678", "mobile"), ("01012345678", "mobile"),
])
def test_personal_data_is_found_and_not_printed(repo, text, kind):
    write(repo, "data/a.csv", f"name,value\n홍길동,{text}\n")
    code, output = run(repo, "check_repo.py")
    assert code == 1
    assert f"data/a.csv: {kind}" in output
    assert "line 2" in output
    assert text not in output


@pytest.mark.parametrize("text", ["9001011234567", "901301-1234567", "4111111111111112", "02-1234-5678", "20261224123456789012", "1.0101234567"])
def test_ordinary_numbers_pass(repo, text):
    write(repo, "data/a.csv", f"{text}\n")
    assert run(repo, "check_repo.py") == (0, "OK\n")


def test_old_korean_text_and_excel_files_are_read(repo):
    (repo / "old.csv").write_bytes(f"이름,{RESIDENT}\n".encode("cp949"))
    with zipfile.ZipFile(repo / "book.xlsx", "w") as book:
        book.writestr("xl/sharedStrings.xml", "<sst><si><r><t>010-1234</t></r><r><t>-5678</t></r></si></sst>")
        book.writestr("xl/worksheets/sheet1.xml", '<worksheet><c r="A1"><v>4111111111111111</v></c></worksheet>')
    output = run(repo, "check_repo.py")[1]
    assert "old.csv: resident" in output
    assert "book.xlsx: mobile phone number, sharedStrings" in output
    assert "book.xlsx: card number, worksheets/sheet1" in output


def test_synthetic_data_needs_a_reason(repo):
    write(repo, "data/a.csv", RESIDENT)
    write(repo, ".aigenenv/allowed-data.txt", "data/a.csv\n")
    assert run(repo, "check_repo.py")[0] == 2
    write(repo, ".aigenenv/allowed-data.txt", "data/a.csv\tmade up for the import test\n")
    assert run(repo, "check_repo.py")[0] == 0


@pytest.mark.parametrize(("name", "text"), [
    (".vscode/tasks.json", '{"tasks": [{"runOptions": {"runOn": "folderOpen"}}]}'),
    ("sitecustomize.py", ""), ("a.pth", "import x"),
    (".mcp.json", '{"mcpServers": {"a": {"command": "npx", "args": ["-y", "@scope/tool"]}}}'),
    (".mcp.json", '{"mcpServers": {"a": {"command": "npx", "args": ["-y", "tool@latest"]}}}'),
    (".mcp.json", '{"mcpServers": {"a": {"command": "cmd", "args": ["/c", "npx", "-y", "tool"]}}}'),
    (".vscode/mcp.json", '{"servers": {"a": {"command": "uvx", "args": ["--from", "tool", "run-it"]}}, /* why */ }'),
    ("opencode.json", '{"mcp": {"a": {"command": ["uv", "tool", "run", "tool"]}}}'),
])
def test_settings_that_run_by_themselves_are_found(repo, name, text):
    write(repo, name, text)
    code, output = run(repo, "check_repo.py")
    assert (code, output.count("DIFF")) == (1, 1)


@pytest.mark.parametrize("command", [
    '"npx", "args": ["-y", "@scope/tool@1.2.3"]', '"uvx", "args": ["tool==1.2"]', '"uv", "args": ["run", "server.py"]',
    '"node", "args": ["server.js"]', '"node"',
])
def test_pinned_and_local_servers_pass(repo, command):
    write(repo, ".mcp.json", f'{{"mcpServers": {{"a": {{"command": {command}}}}}}}')
    assert run(repo, "check_repo.py") == (0, "OK\n")


def test_a_copied_library_must_match_its_record(repo):
    write(repo, "src/app/web/static/vendor/htmx.min.js", "x")
    assert run(repo, "check_repo.py")[0] == 1
    write(repo, "DECISIONS.md", "htmx 2.0.9, SHA-256 2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881\n")
    assert run(repo, "check_repo.py") == (0, "OK\n")


def test_ignored_files_are_not_read(repo):
    write(repo, ".gitignore", "local/\n")
    write(repo, "local/a.csv", RESIDENT)
    assert run(repo, "check_repo.py") == (0, "OK\n")


def test_outside_a_fence_the_check_says_so(repo):
    write(repo, ".aigenenv/project.json", '{"agent": "claude", "archetype": ""}')
    write(repo, ".claude/settings.json", "{}")
    code, output = run(repo, "check_fence.py")
    assert code == 1
    assert "can write outside the project" in output
    assert "can change .claude/settings.json" in output
    assert "can change .git/config" in output
    assert "cannot write in" in output  # this test has no worktrees folder
    assert not list(repo.rglob("aigenenv-probe-*")) + list(repo.parent.glob("aigenenv-probe-*"))


def test_codex_checks_the_refused_site_by_itself(repo):
    write(repo, ".aigenenv/project.json", '{"agent": "codex", "archetype": ""}')
    output = run(repo, "check_fence.py")[1]
    assert "example.com" not in output
    assert run(repo, "check_fence.py", "--site")[1] in ("OK\n", "DIFF: a command can reach https://example.com\n")


@pytest.mark.parametrize("value", ["990000-1234567", "010-0000-1234", "01000001234", "4242-4242-4242-4241"])
def test_values_that_cannot_be_real_pass(repo, value):
    write(repo, "data/a.csv", f"{value}\n")
    assert run(repo, "check_repo.py") == (0, "OK\n")


def test_an_allowed_file_needs_its_list_in_the_scope(repo):
    write(repo, "data/a.csv", "010-1234-5678\n")
    write(repo, ".aigenenv/allowed-data.txt", "data/a.csv\tmade up, confirmed by the human\n")
    assert run(repo, "check_repo.py") == (0, "OK\n")
    assert scope(repo, "--scope", "data")[0] == 1
    assert scope(repo, "--scope", "data", ".aigenenv/allowed-data.txt") == (0, "OK\n")
