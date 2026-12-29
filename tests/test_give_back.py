"""AIGenEnv is removed: what it added to the agents' settings goes, and what the human wrote stays."""

import json
import subprocess

import fence
import give_back
import pc
import pytest
import set_up_project
from codex import host as codex

FILES = {"claude": ".claude/settings.json", "codex": ".codex/config.toml", "copilot": ".copilot/settings.json"}
MINE = {"claude": '{"theme": "dark", "env": {"A": "1"}}', "codex": 'model = "m"\n\n[tui]\ntheme = "dark"\n', "copilot": '{"theme": "dark"}'}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    private = tmp_path / "users/me/.aigenenv"
    places = {"HOME": tmp_path / "users/me", "PRIVATE": private, "ADDED": private / "only-projects.json", "GIVEN": private / "added-settings.json",
              "COMMAND_LOG": private / "logs", "SCOPE": tmp_path / "scope.txt"}
    for name, place in places.items():
        monkeypatch.setattr(pc, name, place)
    monkeypatch.setattr(fence, "problem", lambda agent: "")
    pc.SCOPE.write_text("projects\n", encoding="utf-8")
    repo = tmp_path / "work" / "app"
    subprocess.run(["git", "init", "--quiet", "--initial-branch", "main", str(repo)], check=True)
    monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
    for number, (name, value) in enumerate({"user.name": "T", "user.email": "t@example.invalid"}.items()):
        monkeypatch.setenv(f"GIT_CONFIG_KEY_{number}", name)
        monkeypatch.setenv(f"GIT_CONFIG_VALUE_{number}", value)
    return repo


def set_up(repo, agent):
    set_up_project.run(set_up_project.parse([str(repo), "--agent", agent, "--yes", "--no-shortcut"]))


def everything_of_mine() -> dict[str, str]:
    files = [file for file in pc.HOME.rglob("*") if file.is_file() and pc.PRIVATE not in file.parents and not file.name.endswith(".before-aigenenv")]
    return {file.relative_to(pc.HOME).as_posix(): file.read_text(encoding="utf-8") for file in files}


@pytest.mark.parametrize("agent", list(set_up_project.HOSTS))
def test_nothing_is_left_where_there_was_nothing(repo, agent):
    set_up(repo, agent)
    set_up(repo.with_name("second"), agent)
    assert not list(pc.HOME.rglob("*.before-aigenenv"))
    assert give_back.main() == 0
    left = everything_of_mine()
    if agent == "codex":  # the human's folder stays trusted
        assert codex.parsed(left.pop(".codex/config.toml")).keys() == {"projects"}
    assert left == {}
    assert not any((repo / name).is_file() for name in set_up_project.HOSTS[agent].files(set_up_project.load_project(repo)))
    assert (repo / "GLOBAL_RULES.md").is_file()
    assert subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True, check=True).stdout == ""


@pytest.mark.parametrize("agent", list(FILES))
def test_the_humans_own_settings_stay(repo, agent):
    file = pc.HOME / FILES[agent]
    file.parent.mkdir(parents=True)
    file.write_text(MINE[agent], encoding="utf-8")
    set_up(repo, agent)
    set_up(repo.with_name("second"), agent)
    assert file.read_text(encoding="utf-8") != MINE[agent]
    if agent == "codex":
        file.write_text(file.read_text(encoding="utf-8") + "\n[since]\nx = 1\n", encoding="utf-8")
    else:
        file.write_text(json.dumps(json.loads(file.read_text(encoding="utf-8")) | {"since": 1}), encoding="utf-8")
    assert give_back.main() == 0
    after = file.read_text(encoding="utf-8")
    if agent == "codex":
        now = codex.parsed(after)
        assert now.pop("projects") and now == codex.parsed(MINE[agent]) | {"since": {"x": 1}}
    else:
        assert json.loads(after) == json.loads(MINE[agent]) | {"since": 1}


def test_also_after_a_change_of_the_agent_and_a_new_installation(repo):
    set_up(repo, "claude")
    set_up(repo, "copilot")
    assert give_back.main() == 0
    assert everything_of_mine() == {}
    set_up(repo, "claude")
    assert (repo / ".claude/settings.json").is_file() and everything_of_mine()
    assert give_back.main() == 0
    assert everything_of_mine() == {}


def test_a_file_that_cannot_be_read_stops_nothing_else(repo, capsys):
    set_up(repo, "claude")
    (pc.HOME / ".claude/settings.json").write_text("{ broken", encoding="utf-8")
    assert give_back.main() == 1
    assert "settings.json" in capsys.readouterr().err
    assert not (repo / ".claude/settings.json").exists()
    assert pc.GIVEN.is_file()  # for the next try
