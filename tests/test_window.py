"""The VS Code window for a project: its panel gets the fence that the start command gives."""

import json

import pytest

import pc
import set_up_project
import window


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(pc, "PRIVATE", tmp_path / "private")
    monkeypatch.setattr(pc, "SCOPE", tmp_path / "scope.txt")
    (tmp_path / "app").mkdir()

    def made(agent):
        return pc.Project(repo=tmp_path / "app", agent=agent)

    return made


def settings(project):
    return json.loads((project.private / "vscode/User/settings.json").read_text(encoding="utf-8"))


def test_copilots_panel_has_the_same_fence_as_the_start_command(project):
    copilot = project("copilot")
    options = window.prepare(copilot)
    host = set_up_project.HOSTS["copilot"]
    policy = host.user_files(copilot)[host.project_folder() / "settings.json"]["sandbox"]["userPolicy"]
    given = settings(copilot)
    paths = given["chat.agent.sandbox.fileSystem.userConfiguredPaths"]
    assert given["chat.agent.sandbox.enabled"] == "on"
    assert given["chat.agent.sandbox.allowUnsandboxedCommands"] is False
    assert given["chat.editor.localAgent.enabled"] is False
    assert paths["deniedPaths"] == policy["filesystem"]["deniedPaths"]
    assert paths["readwritePaths"] == [str(copilot.repo / ".git"), str(copilot.worktrees)]
    assert str(copilot.repo / ".github/agents") in paths["readonlyPaths"]
    assert not any("$" in path for path in paths["readwritePaths"])
    opened = json.loads(open(options[-1], encoding="utf-8").read())
    assert opened == {"folders": [{"path": str(copilot.repo)}], "settings": {"chat.disableAIFeatures": False}}


def test_antigravitys_panel_reads_the_projects_settings(project):
    antigravity = project("antigravity")
    options = window.prepare(antigravity)
    file = set_up_project.HOSTS["antigravity"].session_settings(antigravity)
    assert settings(antigravity) == {"antigravity.serverArgs": ["--settings", str(file)]}
    assert options[-1] == str(antigravity.repo)


def test_a_weakened_setting_is_put_back_and_the_humans_own_stay(project):
    copilot = project("copilot")
    window.prepare(copilot)
    file = copilot.private / "vscode/User/settings.json"
    changed = settings(copilot) | {"workbench.colorTheme": "Mine", "chat.agent.sandbox.enabled": "off"}
    changed["chat.agent.sandbox.fileSystem.userConfiguredPaths"]["readwritePaths"].append("/")
    file.write_text(json.dumps(changed), encoding="utf-8")
    window.prepare(copilot)
    assert settings(copilot)["workbench.colorTheme"] == "Mine"
    assert settings(copilot)["chat.agent.sandbox.enabled"] == "on"
    assert "/" not in settings(copilot)["chat.agent.sandbox.fileSystem.userConfiguredPaths"]["readwritePaths"]
