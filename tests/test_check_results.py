"""check_results.py on a small repository with a tag."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_results.py"


@pytest.fixture
def app(tmp_path):
    (tmp_path / "uv.lock").write_text("x", encoding="utf-8")
    (tmp_path / "a.py").write_text("x = 1  # noqa: S101 made up\n", encoding="utf-8")
    commit = ["-c", "user.name=a", "-c", "user.email=a@example.invalid", "commit", "-qm", "x"]
    for command in (["init", "-q"], ["add", "-A"], commit, ["tag", "v0.1.0"]):
        subprocess.run(["git", "-C", tmp_path, *command], check=True)
    return tmp_path


def call(app, *arguments, **more):
    env = {name: value for name, value in os.environ.items() if not name.startswith("GITHUB_")} | more
    command = [sys.executable, SCRIPT, *map(str, arguments)]
    return subprocess.run(command, cwd=app, env=env, capture_output=True, text=True, encoding="utf-8", check=False)


def junit(app, inside):
    (app / "results").mkdir(exist_ok=True)
    (app / "results/unit.xml").write_text(f"<testsuites><testsuite>{inside}</testsuite></testsuites>", encoding="utf-8")


def test_a_check_keeps_its_exit_code(app):
    assert call(app, "run", "lint", "--", sys.executable, "-c", "raise SystemExit(3)").returncode == 3
    assert call(app, "collect", "results", "--out", "out").returncode == 1


def test_nothing_checked_is_an_error(app):
    (app / "results").mkdir()
    assert call(app, "collect", "results", "--out", "out").returncode == 2


def test_requirements_skips_and_exceptions(app):
    junit(app, '<testcase classname="t" name="test_R3_adds"/><testcase name="PR5x"/>'
               '<testcase name="b"><properties><property name="requirement" value="R12"/></properties></testcase>'
               '<testcase name="R4: c"><skipped message="needs Windows"/></testcase>')
    call(app, "run", "unit", "--", sys.executable, "-c", "")
    assert call(app, "collect", "results", "--out", "out", "--notes", "notes.md").returncode == 0
    found = json.loads((app / "out/check-results.json").read_text(encoding="utf-8"))
    tests = found["tests"][0]["tests"]
    assert [test["requirements"] for test in tests] == [["R3"], [], ["R12"], ["R4"]]
    assert tests[3]["reason"] == "needs Windows"
    assert found["exceptions"] == [{"where": "a.py:1", "rule": "noqa: S101", "reason": "made up"}]
    assert found["tag"] == "v0.1.0"
    assert "uv.lock" in found["lockfiles"]
    assert "1 without a requirement number" in (app / "notes.md").read_text(encoding="utf-8")


def test_no_secret_log_or_folder_gets_in(app):
    junit(app, '<testcase name="R1: a"><failure message="log-text">log-text</failure><system-out>log-text</system-out></testcase>')
    call(app, "run", "scan", "--", sys.executable, "-c", "print('log-text')", "abc-123-value", app, DEPLOY_TOKEN="abc-123-value")
    assert call(app, "collect", "results", "--out", "out").returncode == 1
    text = "".join(file.read_text(encoding="utf-8") for file in (app / "out").iterdir())
    assert "<DEPLOY_TOKEN>" in text
    assert "abc-123-value" not in text
    assert str(app) not in text
    assert text.count("log-text") == 2  # only the command itself, once in each file


def test_a_broken_report_is_named(app):
    call(app, "run", "unit", "--", sys.executable, "-c", "")
    (app / "results/unit.xml").write_text("<a", encoding="utf-8")
    done = call(app, "collect", "results", "--out", "out")
    assert done.returncode == 2
    assert "unit.xml" in done.stderr
