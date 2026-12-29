"""The human's choice where the coding agents work: only in AIGenEnv projects, or in other folders too."""

import json
import shutil
import subprocess
from pathlib import Path

import fence
import pc
import pytest
import scope
import set_up_project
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
