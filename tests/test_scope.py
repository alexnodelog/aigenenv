"""The human's choice where the coding agents work: only in AIGenEnv projects, or in other folders too."""

import json
import shutil
import subprocess
from pathlib import Path

import changed
import fence
import pc
import pytest
import scope
import set_up_project
import start
from copilot import host as copilot

HOOK = Path(__file__).resolve().parent.parent / "hosts" / "only_projects" / "only-projects.mjs"


def refuses(agent: str, given: str) -> bool:
    ended = subprocess.run([shutil.which("node"), str(HOOK), agent], input=given, capture_output=True, text=True, encoding="utf-8", check=False)
    if agent in ("copilot", "antigravity"):
        return "deny" in ended.stdout
    return ended.returncode == 2


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js runs the hook")
@pytest.mark.parametrize("agent", ["claude", "codex", "copilot", "antigravity"])
def test_the_hook_refuses_every_folder_that_is_no_project(tmp_path, agent):
    def asked(folder: Path) -> str:
        folder.mkdir(parents=True, exist_ok=True)
        return json.dumps({"workspacePaths": [str(folder)]} if agent == "antigravity" else {"cwd": str(folder)})

    (tmp_path / "app" / ".aigenenv").mkdir(parents=True)
    (tmp_path / "app" / ".aigenenv" / "project.json").write_text("{}", encoding="utf-8")
    for name in ("app", "app/src/deep", "app.worktrees/t1"):
        assert not refuses(agent, asked(tmp_path / name)), name
    for name in ("other", "app2", "other.worktrees/t1", "."):
        assert refuses(agent, asked(tmp_path / name)), name
    for given in ("", "{}", "no JSON", '{"workspacePaths": []}', '{"cwd": null}'):
        assert refuses(agent, given), given


def test_going_back_takes_out_only_what_was_added():
    before = {"theme": "dark", "sandbox": {"enabled": False}, "sites": ["a", "b"]}
    ours = {"sandbox": {"enabled": True, "failIfUnavailable": True}, "sites": ["b", "c"], "hooks": {"x": [1]}}
    now = set_up_project.merge(before, ours) | {"added_later": 1}
    assert scope.take_out(now, ours, before) == before | {"added_later": 1}
    assert scope.take_out(ours, ours, {}) == {}


def test_a_changed_choice_reaches_the_projects_and_the_settings(tmp_path, monkeypatch):
    for name, place in {"HOME": tmp_path / "users/me", "PRIVATE": tmp_path / "users/me/.aigenenv", "ADDED": tmp_path / "users/me/.aigenenv/only-projects.json", "GIVEN": tmp_path / "users/me/.aigenenv/added-settings.json", "COMMAND_LOG": tmp_path / "users/me/.aigenenv/logs", "SCOPE": tmp_path / "scope.txt"}.items():
        monkeypatch.setattr(pc, name, place)
    monkeypatch.setattr(fence, "problem", lambda agent: "")
    repo, settings = tmp_path / "work" / "app", pc.HOME / ".copilot" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text('{"theme": "dark"}', encoding="utf-8")
    subprocess.run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)], check=True)
    for name, value in {"user.name": "T", "user.email": "t@example.invalid"}.items():
        subprocess.run(["git", "-C", str(repo), "config", name, value], check=True)
    editor = repo / ".vscode" / "settings.json"

    set_up_project.run(set_up_project.parse([str(repo), "--agent", "copilot", "--yes", "--no-shortcut"]))
    assert json.loads(settings.read_text(encoding="utf-8")) == {"theme": "dark"}
    assert "chat.disableAIFeatures" in editor.read_text(encoding="utf-8")
    assert "COPILOT_HOME" in copilot.start(set_up_project.load_project(repo))[1]

    pc.SCOPE.write_text("projects\n", encoding="utf-8")
    assert scope.main() == 0
    assert json.loads(settings.read_text(encoding="utf-8"))["sandbox"]["enabled"] is True
    assert "chat.disableAIFeatures" in editor.read_text(encoding="utf-8")
    assert "COPILOT_HOME" not in copilot.start(set_up_project.load_project(repo))[1]
    whole = settings.read_text(encoding="utf-8")
    settings.write_text('{"theme": "dark"}', encoding="utf-8")
    with pytest.raises(pc.SetupError):  # the fence would leave the user's folder open
        copilot.start(set_up_project.load_project(repo))
    settings.write_text(whole, encoding="utf-8")

    pc.SCOPE.write_text("everywhere\n", encoding="utf-8")
    assert scope.main() == 0
    assert json.loads(settings.read_text(encoding="utf-8")) == {"theme": "dark"}
    assert not (pc.HOME / ".copilot" / "hooks" / "aigenenv.json").exists()
    assert "chat.disableAIFeatures" in editor.read_text(encoding="utf-8")


@pytest.fixture
def light(tmp_path, monkeypatch):
    """Makes a project without the fence."""
    home = tmp_path / "users/me"
    for name, place in {"HOME": home, "PRIVATE": home / ".aigenenv", "ADDED": home / ".aigenenv/only-projects.json", "GIVEN": home / ".aigenenv/added-settings.json", "COMMAND_LOG": home / ".aigenenv/logs"}.items():
        monkeypatch.setattr(pc, name, place)
    monkeypatch.setattr(fence, "problem", lambda agent: "")

    def make(agent: str) -> Path:
        repo = tmp_path / "work" / agent
        subprocess.run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)], check=True)
        for name, value in {"user.name": "T", "user.email": "t@example.invalid"}.items():
            subprocess.run(["git", "-C", str(repo), "config", name, value], check=True)
        set_up_project.run(set_up_project.parse([str(repo), "--agent", agent, "--not-isolated", "--yes", "--no-shortcut"]))
        return repo

    return make


@pytest.mark.parametrize("agent", list(set_up_project.HOSTS))
def test_a_project_made_without_the_fence_gets_it(light, capsys, agent):
    repo = light(agent)
    capsys.readouterr()
    assert scope.name_projects() == 0
    assert capsys.readouterr().out.startswith(f"? {repo} (")
    assert scope.give_fence() == 0
    said = capsys.readouterr().out
    assert f"보호를 켰습니다: {repo}" in said and "직접 만든 설정" not in said
    project = set_up_project.load_project(repo)
    assert project.isolated and scope.without_fence() == []
    start.check(project)
    # As if it always had the fence: nothing of the time without it is left, and no question about a change.
    assert changed.right_settings(project) == {} and changed.changed_files(repo) == {}
    for path, ours in set_up_project.HOSTS[agent].user_files(project).items():
        if path.is_relative_to(repo):
            assert json.loads(path.read_text(encoding="utf-8")) == ours
    assert not set_up_project.git(repo, "status", "--porcelain")


@pytest.mark.parametrize(("agent", "name"), [("claude", ".claude/settings.json"), ("antigravity", ".agents/hooks.json")])
def test_settings_of_the_humans_own_are_kept_when_the_fence_replaces_them(light, capsys, agent, name):
    repo = light(agent)
    file = repo / name
    own = (json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}) | {"mine": {"a": 1}}
    file.write_text(json.dumps(own), encoding="utf-8")
    scope.give_fence()
    project = set_up_project.load_project(repo)
    assert json.loads((project.private / "before" / name).read_text(encoding="utf-8")) == own
    assert "직접 만든 설정" in capsys.readouterr().out
    start.check(project)


def test_a_project_that_cannot_have_the_fence_stays_and_is_named(light, capsys, monkeypatch):
    repo = light("claude")
    rule = repo / "GLOBAL_RULES.md"
    rule.write_text("changed", encoding="utf-8")
    capsys.readouterr()
    assert scope.give_fence() == 0
    assert "! 보호를 켜지 못한 프로젝트" in (said := capsys.readouterr().out) and "커밋하지 않은 변경" in said
    assert rule.read_text(encoding="utf-8") == "changed" and len(scope.without_fence()) == 1
    monkeypatch.setattr(fence, "problem", lambda agent: "no fence here")
    for work in (scope.name_projects, scope.give_fence):
        work()
        assert capsys.readouterr().out == f"! 보호를 켜지 못한 프로젝트: {repo} (Claude Code). no fence here\n"
