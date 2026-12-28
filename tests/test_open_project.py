"""One icon for each project: it opens the chosen coding agent in the chosen place."""

import json
from dataclasses import replace

import pytest

import open_project
import pc
import set_up_project as setup


@pytest.fixture
def made(tmp_path, monkeypatch):
    """A project's records, without the rest of a set-up, and the icons and places that were opened."""
    monkeypatch.setattr(pc, "PRIVATE", tmp_path / "private")
    monkeypatch.setattr(setup.shortcut, "make_link", lambda name, script, words: icons.append((name, script.name, words)))
    icons, opened = [], []
    monkeypatch.setattr(open_project.start, "main", lambda words: opened.append("terminal") or 0)
    monkeypatch.setattr(open_project.window, "main", lambda words: opened.append("vscode") or 0)
    project = pc.Project(tmp_path / "app", "copilot")
    setup.write_file(project.repo / setup.RECORD, json.dumps({"agent": "copilot", "archetype": "", "modules": [], "own_rule": ""}))
    return project, icons, opened


def remember(project):
    setup.write_file(project.private / "here.json", setup.here(project))


@pytest.mark.parametrize("place", ["terminal", "vscode"])
def test_the_icon_opens_the_chosen_place(made, place):
    project, _, opened = made
    remember(replace(project, place=place))
    assert open_project.main([str(project.repo)]) == 0
    assert opened == [place]


@pytest.mark.parametrize(("place", "told"), [("terminal", 0), ("vscode", 1)])
def test_a_new_version_is_told_once_wherever_it_opens(made, monkeypatch, place, told):
    project, _, _ = made
    remember(replace(project, place=place))
    calls = []
    monkeypatch.setattr(open_project.new_version, "remind", lambda: calls.append(1))
    monkeypatch.setattr(open_project.sys.stdin, "isatty", lambda: True, raising=False)
    open_project.main([str(project.repo)])
    assert len(calls) == told  # start.py, replaced here, tells for its own window


def test_a_project_from_before_the_choice_opens_in_the_agents_window(made):
    project, _, opened = made
    setup.write_file(project.private / "here.json", json.dumps({"repo": str(project.repo), "isolated": True}))
    open_project.main([str(project.repo)])
    assert opened == ["terminal"]


def test_a_panel_that_needs_the_fence_is_not_opened_without_it(made):
    project, _, opened = made
    remember(replace(project, place="vscode", isolated=False))
    open_project.main([str(project.repo)])
    assert opened == ["terminal"]


def test_changing_the_place_keeps_the_rest_and_the_same_icon(made):
    project, icons, _ = made
    project = replace(project, agent="claude")
    setup.write_file(project.repo / setup.RECORD, json.dumps({"agent": "claude", "archetype": "", "modules": [], "own_rule": ""}))
    remember(replace(project, isolated=False))
    setup.change_place(project.repo, "vscode")
    changed = setup.load_project(project.repo)
    assert (changed.place, changed.isolated, changed.agent) == ("vscode", False, "claude")
    assert icons == [("app", "open_project.py", [str(project.repo)])]


def test_without_the_fence_copilot_is_not_moved_to_vscode(made):
    project, icons, _ = made
    remember(replace(project, isolated=False))
    with pytest.raises(pc.SetupError):
        setup.change_place(project.repo, "vscode")
    assert (setup.load_project(project.repo).place, icons) == ("terminal", [])


@pytest.mark.parametrize(("agent", "place"), [("copilot", "terminal"), ("claude", "vscode")])
def test_the_place_is_asked_only_where_there_is_a_choice(tmp_path, monkeypatch, agent, place):
    monkeypatch.setattr(pc, "PRIVATE", tmp_path / "private")
    monkeypatch.setattr(setup, "ask_place", lambda: "vscode")
    project, _ = setup.choose(setup.parse([str(tmp_path / "app"), "--agent", agent, "--not-isolated"]), tmp_path / "app")
    assert project.place == place


@pytest.mark.parametrize(("answers", "place"), [([""], "terminal"), (["1"], "terminal"), (["x", "2"], "vscode")])
def test_the_place_is_asked_in_a_new_project(monkeypatch, answers, place):
    monkeypatch.setattr("builtins.input", lambda question: answers.pop(0))
    assert setup.ask_place() == place
