"""A project's own copy of AIGenEnv's files: a change is told at the start, and the human decides."""

import io
import json

import pytest

import changed
import set_up_project as setup
from test_set_up_project import home, repo, set_up, status  # noqa: F401 the fixtures

SKILL = ".claude/skills/discover/SKILL.md"


@pytest.fixture
def project(repo):  # noqa: F811
    set_up(repo, "--agent", "claude", "--not-isolated")
    return setup.load_project(repo)


def answer(monkeypatch, *answers):
    left = list(answers)
    monkeypatch.setattr("builtins.input", lambda question: left.pop(0))
    return left


def test_nothing_is_asked_when_nothing_changed(project, monkeypatch):
    answer(monkeypatch)
    changed.ask(project)


@pytest.mark.parametrize("committed", [False, True])
def test_a_changed_and_a_missing_file_are_put_back(project, monkeypatch, capsys, committed):
    file, gone = project.repo / SKILL, project.repo / "GLOBAL_RULES.md"
    before = file.read_text(encoding="utf-8")
    file.write_text(before + "more\n", encoding="utf-8")
    gone.unlink()
    if committed:
        setup.git(project.repo, "commit", "-qam", "changed")
    answer(monkeypatch, "2")
    changed.ask(project)
    said = capsys.readouterr().out
    assert SKILL in said and "GLOBAL_RULES.md (없어짐)" in said
    assert file.read_text(encoding="utf-8") == before and gone.is_file() and status(project.repo) == ""


def test_a_change_the_human_keeps_is_not_asked_again_until_it_changes_more(project, monkeypatch):
    file = project.repo / SKILL
    file.write_text("mine\n", encoding="utf-8")
    left = answer(monkeypatch, "", "1")
    changed.ask(project)
    changed.ask(project)
    assert left == ["1"]
    file.write_text("mine, more\n", encoding="utf-8")
    changed.ask(project)
    assert left == [] and len(json.loads((project.private / "changed.json").read_text())) == 1


def test_it_opens_when_nobody_can_answer(project, monkeypatch):
    (project.repo / "GLOBAL_RULES.md").write_text("changed", encoding="utf-8")
    monkeypatch.setattr("sys.stdin", io.StringIO())
    changed.ask(project)
    assert not (project.private / "changed.json").exists()


@pytest.mark.parametrize("agent", ["claude", "opencode", "codex", "copilot", "antigravity"])
def test_settings_that_no_longer_refuse_are_told_and_put_back(repo, monkeypatch, capsys, agent):  # noqa: F811
    set_up(repo, "--agent", agent, "--not-isolated")
    project = setup.load_project(repo)
    made = json.loads((project.private / setup.SETTINGS).read_text(encoding="utf-8"))
    files = {setup.Path(name): None for name in [*made["whole"], *made["added"]]}
    assert files
    answer(monkeypatch)
    changed.ask(project)
    for file in files:
        files[file] = file.read_text(encoding="utf-8")
        file.unlink()
    answer(monkeypatch, "2")
    changed.ask(project)
    assert "거절하지 못할 수 있습니다" in capsys.readouterr().out
    assert {file: file.read_text(encoding="utf-8") for file in files} == files and status(repo) == ""


def test_only_our_part_of_a_shared_file_counts(project, monkeypatch):
    file = project.repo / ".claude/settings.local.json"
    now = json.loads(file.read_text(encoding="utf-8"))
    now["permissions"]["allow"] = ["Bash(ls:*)"]
    file.write_text(json.dumps(now), encoding="utf-8")
    left = answer(monkeypatch, "2", "1")
    changed.ask(project)
    assert len(left) == 2  # the human's own yes is no change of ours
    file.write_text(json.dumps(now | {"hooks": {}, "disableAllHooks": True}), encoding="utf-8")
    changed.ask(project)
    assert json.loads(file.read_text(encoding="utf-8")) == now
    file.write_text(json.dumps(now | {"hooks": {}}), encoding="utf-8")
    changed.ask(project)
    changed.ask(project)  # kept, and not asked again
    assert left == []


def test_unreadable_settings_do_not_stop_the_start(project, monkeypatch, capsys):
    answer(monkeypatch)
    (project.repo / ".claude/settings.local.json").write_text("{", encoding="utf-8")
    changed.ask(project)
    assert "settings.local.json" in capsys.readouterr().out
