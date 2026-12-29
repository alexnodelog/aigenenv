"""Local only: who may have it, what the project then gets, and what stops the start. The agents themselves run in tests/pc."""

import json

import local_model
import menu
import pc
import pytest
import set_up_project as setup
import start
import window
from test_menu import answers  # noqa: F401  (a fixture)
from test_set_up_project import home, repo, set_up  # noqa: F401  (the fixtures)

MODEL = "gpt-oss:20b"


@pytest.fixture(autouse=True)
def ollama(monkeypatch):
    """What Ollama says on this PC. A test changes it."""
    here = {
        "/api/tags": {"models": [{"name": MODEL}, {"name": "far:cloud", "remote_host": "https://ollama.com"}, {"name": "embed", "capabilities": ["embedding"]}]},
        "/api/ps": {"models": [{"name": MODEL, "context_length": 64_000}]}, "/api/generate": {"done": True},
    }

    def ask(path, question=None, seconds=5):
        if path not in here:
            raise ConnectionRefusedError
        return here[path]
    monkeypatch.setattr(local_model, "ask", ask)
    return here


def test_only_models_of_this_pc_that_use_tools_are_offered(ollama):
    assert local_model.models() == [MODEL]
    ollama.clear()
    assert local_model.models() == []


@pytest.mark.parametrize("agent", local_model.AGENTS)
def test_the_choice_stays_and_going_back_leaves_nothing_of_it(repo, agent):  # noqa: F811
    set_up(repo, "--agent", agent)
    before = {path: path.read_bytes() for path in repo.rglob("*") if path.is_file() and ".git" not in path.parts}
    plain = setup.HOSTS[agent].start(setup.load_project(repo)) if agent != "copilot" else None
    set_up(repo, "--local-only", MODEL)
    set_up(repo)
    project = setup.load_project(repo)
    assert project.local == MODEL
    command, environment = setup.HOSTS[agent].start(project)
    settings = "".join(setup.as_text(value) for value in setup.HOSTS[agent].files(project).values())
    assert MODEL in " ".join(command) + json.dumps(environment) + settings
    assert setup.git(repo, "status", "--porcelain") == ""
    set_up(repo, "--local-only", "off")
    assert setup.load_project(repo).local == ""
    assert {path: path.read_bytes() for path in repo.rglob("*") if path.is_file() and ".git" not in path.parts} == before
    assert plain is None or setup.HOSTS[agent].start(setup.load_project(repo)) == plain


def test_it_goes_along_to_another_agent_but_not_to_antigravity(repo):  # noqa: F811
    set_up(repo, "--agent", "claude", "--local-only", MODEL)
    set_up(repo, "--agent", "codex")
    assert setup.load_project(repo).local == MODEL
    with pytest.raises(pc.SetupError, match="로컬 전용을 쓸 수 없습니다"):
        set_up(repo, "--agent", "antigravity")
    assert setup.load_project(repo).agent == "codex"


@pytest.mark.parametrize(("arguments", "reason"), [
    (("--not-isolated",), "전체 설치에서만"), (("--place", "vscode"), "에이전트 화면에서만"),
])
def test_no_local_only_where_it_would_not_hold(repo, arguments, reason):  # noqa: F811
    with pytest.raises(pc.SetupError, match=reason):
        set_up(repo, "--agent", "claude", "--local-only", MODEL, *arguments)


@pytest.mark.parametrize("model", ["far:cloud", "missing:1b"])
def test_a_model_that_is_not_on_this_pc_is_refused(repo, model):  # noqa: F811
    with pytest.raises(pc.SetupError, match="이 PC에 없습니다"):
        set_up(repo, "--agent", "claude", "--local-only", model)


def test_it_does_not_open_in_vscode(repo, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude", "--place", "vscode")
    set_up(repo, "--local-only", MODEL)
    assert setup.load_project(repo).place == "terminal"
    with pytest.raises(pc.SetupError, match="에이전트 화면에서만"):
        setup.change_place(repo, "vscode")
    assert window.main([str(repo)]) == 1
    assert "로컬 전용" in capsys.readouterr().err


def test_every_tier_runs_on_the_local_model_and_the_humans_table_stays(repo):  # noqa: F811
    set_up(repo, "--agent", "opencode")
    tiers = repo / setup.TIERS
    tiers.write_text("light: opencode/some-model\n", encoding="utf-8")
    set_up(repo, "--local-only", MODEL)
    assert "model:" not in (repo / ".opencode/agents/builder-light.md").read_text(encoding="utf-8")
    assert tiers.read_text(encoding="utf-8") == "light: opencode/some-model\n"


def test_no_start_without_ollama(repo, ollama, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude", "--local-only", MODEL)
    ollama.clear()
    assert start.main([str(repo)]) == 1
    assert "Ollama가 켜져 있지 않거나" in capsys.readouterr().err


@pytest.mark.parametrize(("listed", "right"), [
    (f"ollama/{MODEL}\n", True), (f"ollama/{MODEL}\nopencode/free\n", False), ("", False),
])
def test_opencode_does_not_start_while_it_sees_a_companys_model(repo, monkeypatch, listed, right):  # noqa: F811
    set_up(repo, "--agent", "opencode", "--local-only", MODEL)
    host, project = setup.HOSTS["opencode"], setup.load_project(repo)
    monkeypatch.setattr(host.subprocess, "run", lambda *_, **__: type("Ended", (), {"stdout": listed, "stderr": ""}))
    if right:
        host.check_local(project, "opencode", {})
    else:
        with pytest.raises(pc.SetupError, match="시작하지 않았습니다"):
            host.check_local(project, "opencode", {})


def test_the_organisations_proxy_is_not_asked_for_this_pc(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "intranet.example")
    assert local_model.environment()["NO_PROXY"] == "intranet.example,127.0.0.1,localhost"


def test_the_question_comes_only_where_it_can_work(repo, ollama, answers, capsys):  # noqa: F811
    project = pc.Project(repo, "claude")
    answers("9", "2")
    assert setup.ask_local(project) == MODEL
    answers("")
    assert setup.ask_local(project) == ""
    answers()  # an answer asked for would be an error
    assert setup.ask_local(pc.Project(repo, "antigravity")) == ""
    assert setup.ask_local(pc.Project(repo, "claude", isolated=False)) == ""
    ollama.clear()
    assert setup.ask_local(project) == ""


def test_the_menu_turns_it_on_and_off(repo, answers, monkeypatch, ollama, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude")
    started = []
    monkeypatch.setattr(menu, "run", started.append)
    answers("1", "2")
    menu.change_local()
    set_up(repo, "--local-only", MODEL)
    ollama.clear()  # going back needs no Ollama
    answers("1", "1")
    menu.change_local()
    assert [each.local_only for each in started] == [MODEL, "off"]
    assert f"(지금 로컬 전용: {MODEL})" in capsys.readouterr().out
